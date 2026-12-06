# Scorer training and calibration

Use approved public snapshots and maintain stable idea IDs throughout candidate generation, annotation, training and final evaluation. Keep credentials and local artifacts outside Git.

The Git-ignored files `var/scorer-dataset.jsonl` and `var/verdict-labels.json` currently contain AI-generated draft rows from a private sample. They are not training-ready or human-approved. `labels_for_review.csv` is the spot-check queue; see [label review files](label-review-files.md) for counts, evidence paths and required corrections.

## Dataset and checks

The separately labelled verdict set is a JSON array of objects with idea_id, labelled_by, partition, expected and case fields. The case uses the VerdictInput schema. Use the same canonical idea ID across scorer and verdict labelling so the scorer can exclude every verdict-tuning idea. The candidate builder hashes the canonical origin URL with SHA-256. Use a shared student-maintained identity when several URLs describe one concept.

```sh
python -m jobs.finetune.candidates approved-cards.jsonl --verdict-labels verdict-labels.json > var/candidates.jsonl
python -m jobs.finetune.draft var/candidates.jsonl --tool-url http://127.0.0.1:8005 --max-requests 480 > var/draft-labels.jsonl
python -m jobs.finetune.data scorer-dataset.jsonl --verdict-labels verdict-labels.json
```

The draft step invokes the authorised M5 hosted provider and can incur charges. Use it from an isolated tool instance with the approved provider and configured pricing. Correct the test labels, record the actual reviewers and set hand_checked, then verify at least 300 usable training rows, a separate validation split, and 60 checked test rows. The validator rejects idea overlap, missing levels and fabricated citation IDs.

## GPU run and evaluation

The baseline is `Qwen/Qwen2.5-1.5B-Instruct` at revision `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Use the same revision when serving the base model for comparison. Archive the generated `training.json` with measured loss and settings. The script applies rank-16 LoRA to the attention projections, masks prompt tokens in the loss and merges the fitted adapter after selecting by validation loss. [Pinned Qwen checkpoint](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct/tree/989aa7980e4cf806f80c7fef2b1adb7bc71aa306) · [PEFT LoRA and merging](https://huggingface.co/docs/peft/main/en/conceptual_guides/lora)

```sh
python -m pip install -r requirements.txt -r jobs/finetune/requirements-train.txt
python -m jobs.finetune.train scorer-dataset.jsonl --verdict-labels verdict-labels.json \
  --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306 --output var/trained-scorer
python -m jobs.finetune.compare scorer-dataset.jsonl --verdict-labels verdict-labels.json \
  --base-endpoint http://127.0.0.1:8100/v1/chat/completions --base-model BASE_MODEL_ID \
  --tuned-endpoint http://127.0.0.1:8101/v1/chat/completions --tuned-model TUNED_MODEL_ID \
  --tool-url http://127.0.0.1:8005
python -m eval.tuning verdict-labels.json
```

### Google Colab GPU alternative

If no local CUDA host is available, open [the Colab notebook](../colab/verdictai_scorer_training.ipynb), choose a CUDA GPU runtime, and follow [the Colab instructions](../colab/README.md). The notebook pins the reviewed training-code SHA and Qwen model revision, validates the private input files, runs this same trainer, and downloads merged weights plus metrics and a checksum manifest. Use `colab/requirements.txt`; do not upload `.env` or data that is not cleared for hosted processing. The notebook does not publish the model artifact.

CI builds the offline finetune tooling image. To use the CUDA trainer image, build jobs/finetune/Dockerfile with target gpu-trainer and provide a CUDA-capable host. Publish the merged weights to an authorised release or registry, then load them in the internal OpenAI-compatible model runtime. Point M10 at that endpoint through VERDICT_MODEL_ENDPOINT and set VERDICT_MODEL_ID to its pinned artifact version. The tools service holds hosted credentials and applies its spending envelope.

Convert the merged checkpoint to scorer.gguf with a pinned llama.cpp release and write scorer.gguf.sha256 with sha256sum. Build jobs/finetune/ModelArtifact.Dockerfile using that model folder as the Docker build context and publish the resulting image under the model's immutable tag. Apply k8s/model-runtime.yaml to idea-validator, substitute the published artifact image in k8s/jobs/model-import.yaml, and wait for the import Job to complete. The import checks the GGUF hash and switches the file atomically. Keep the model runtime scaled down during import. Afterward scale it to one replica, verify its readiness, and put VERDICT_MODEL_ENDPOINT=http://model-runtime:8080/v1/chat/completions in the verdict-model ConfigMap. Set VERDICT_MODEL_ID to the model version and restart the scorer Deployment. Routine release delivery leaves the separately loaded model runtime independent of application image rollouts. [llama.cpp container documentation](https://github.com/ggml-org/llama.cpp/blob/master/docs/docker.md)

The comparison prints human-score MAE, share within one point, valid JSON and real-citation rates, latency, price and non-improved examples. The tuning command prints holdout before/after confusion matrices and tracks predicted GO on human NO-GO. Apply a reviewed candidate policy under new version IDs after checking both matrices.

The approved corpus, genuine human annotations, GPU run and published weights are pending. The repository's recorded tests and worked examples are synthetic development evidence.
