pipeline {
    agent any
    options {
        disableConcurrentBuilds()
        timestamps()
        skipDefaultCheckout()
    }
    triggers {
        pollSCM('H/2 * * * *')
        cron( env.BRANCH_NAME == 'main' ? 'H 2 * * *' : '')
    }
    parameters {
        string(name: 'IMAGE_REGISTRY', defaultValue: 'ghcr.io/daniyalalii/verdictai', description: 'Registry and path prefix')
        booleanParam(name: 'REHEARSE', defaultValue: false, description: 'Permit delivery to the test cluster from dev')
    }
    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    env.IMAGE_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                    env.REGISTRY = params.IMAGE_REGISTRY
                }
            }
        }
        stage('Build') {
            when { expression { env.BRANCH_NAME == 'main' || (env.BRANCH_NAME == 'dev' && params.REHEARSE) } }
            steps {
                sh '''
                  set -eu
                  for module in gateway verdict kb; do
                    docker build --file "services/$module/Dockerfile" --tag "$REGISTRY/$module:$IMAGE_SHA" .
                  done
                  docker build --file jobs/ingestion/Dockerfile --tag "$REGISTRY/ingestion:$IMAGE_SHA" .
                '''
            }
        }
        stage('Push') {
            when { expression { env.BRANCH_NAME == 'main' || (env.BRANCH_NAME == 'dev' && params.REHEARSE) } }
            steps {
                withCredentials([usernamePassword(credentialsId: 'verdictai-registry', usernameVariable: 'REGISTRY_USER', passwordVariable: 'REGISTRY_TOKEN')]) {
                    sh '''
                      set +x
                      set -eu
                      export DOCKER_CONFIG=$(mktemp -d)
                      trap 'docker logout "${REGISTRY%%/*}" >/dev/null 2>&1 || true; rm -f "$DOCKER_CONFIG/config.json"; rmdir "$DOCKER_CONFIG" 2>/dev/null || true' EXIT
                      printf '%s' "$REGISTRY_TOKEN" | docker login "${REGISTRY%%/*}" --username "$REGISTRY_USER" --password-stdin
                      for module in gateway verdict kb ingestion; do
                        docker push "$REGISTRY/$module:$IMAGE_SHA"
                      done
                    '''
                }
            }
        }
        stage('Deploy and smoke test') {
            when { expression { env.BRANCH_NAME == 'main' || (env.BRANCH_NAME == 'dev' && params.REHEARSE) } }
            steps {
                withCredentials([file(credentialsId: 'verdictai-test-kubeconfig', variable: 'KUBECONFIG')]) {
                    sh 'sh scripts/deploy-test.sh'
                }
            }
        }
        stage('Nightly validation tests') {
            when { allOf { branch 'main'; triggeredBy 'TimerTrigger' } }
            steps {
                sh '''
                  docker run --rm -v "$WORKSPACE:/project:ro" -w /project python:3.12.13-slim-bookworm \
                    sh -c "pip install --no-cache-dir -r requirements-dev.txt && python -m pytest -p no:cacheprovider -q"
                '''
            }
        }
    }
}
