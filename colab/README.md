# Colab scorer training

Open `verdictai_scorer_training.ipynb` in Google Colab and select a CUDA GPU runtime (T4 or better). The notebook pins the VerdictAI training code to the reviewed handoff commit and uses the repository's LoRA trainer. Upload `requirements.txt`, `scorer-dataset.jsonl`, and `verdict-labels.json` when prompted. The two data files are the private review files under `var/`; do not upload them until their contents are approved for processing by the chosen hosted service.

The notebook validates idea-level splits, reserved verdict IDs, citation IDs, minimum example counts and the CUDA runtime before training. It outputs merged weights, the LoRA adapter, tokenizer files, validation metrics, training configuration and a SHA-256 manifest in a downloadable ZIP. It does not publish the artifact.

The model revision is pinned to `989aa7980e4cf806f80c7fef2b1adb7bc71aa306`. Keep the downloaded archive in the authorized artifact store. Do not commit dataset files, credentials, or trained weights.
