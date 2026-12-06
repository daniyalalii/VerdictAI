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
        stage('Build and verify') {
            when {
                allOf {
                    not { triggeredBy 'TimerTrigger' }
                    expression { env.BRANCH_NAME == 'main' || (env.BRANCH_NAME == 'dev' && params.REHEARSE) }
                }
            }
            steps {
                sh '''
                  set -eu
                  python3 scripts/images.py build --registry "$REGISTRY" --sha "$IMAGE_SHA"
                  docker run --rm "$REGISTRY/evaluation:$IMAGE_SHA" > delivery-evaluation.json
                '''
                archiveArtifacts artifacts: 'delivery-evaluation.json', fingerprint: true
            }
        }
        stage('Push') {
            when {
                allOf {
                    not { triggeredBy 'TimerTrigger' }
                    expression { env.BRANCH_NAME == 'main' || (env.BRANCH_NAME == 'dev' && params.REHEARSE) }
                }
            }
            steps {
                withCredentials([usernamePassword(credentialsId: 'verdictai-registry', usernameVariable: 'REGISTRY_USER', passwordVariable: 'REGISTRY_TOKEN')]) {
                    sh '''
                      set +x
                      set -eu
                      export DOCKER_CONFIG=$(mktemp -d)
                      trap 'docker logout "${REGISTRY%%/*}" >/dev/null 2>&1 || true; rm -f "$DOCKER_CONFIG/config.json"; rmdir "$DOCKER_CONFIG" 2>/dev/null || true' EXIT
                      printf '%s' "$REGISTRY_TOKEN" | docker login "${REGISTRY%%/*}" --username "$REGISTRY_USER" --password-stdin
                      python3 scripts/images.py push --registry "$REGISTRY" --sha "$IMAGE_SHA"
                    '''
                }
            }
        }
        stage('Deploy and smoke test') {
            when {
                allOf {
                    not { triggeredBy 'TimerTrigger' }
                    expression { env.BRANCH_NAME == 'main' || (env.BRANCH_NAME == 'dev' && params.REHEARSE) }
                }
            }
            steps {
                lock(resource: 'verdictai-test-cluster') {
                    withCredentials([file(credentialsId: 'verdictai-test-kubeconfig', variable: 'KUBECONFIG')]) {
                        sh 'sh scripts/deploy-test.sh'
                    }
                }
            }
        }
        stage('Nightly deployed evaluation') {
            when { allOf { branch 'main'; triggeredBy 'TimerTrigger' } }
            steps {
                lock(resource: 'verdictai-test-cluster') {
                    withCredentials([file(credentialsId: 'verdictai-test-kubeconfig', variable: 'KUBECONFIG')]) {
                        sh 'sh scripts/evaluate-release.sh > nightly-evaluation.json'
                    }
                }
            }
            post {
                always { archiveArtifacts artifacts: 'nightly-evaluation.json', allowEmptyArchive: true, fingerprint: true }
            }
        }
    }
}
