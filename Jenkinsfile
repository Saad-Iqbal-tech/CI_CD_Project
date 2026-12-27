// TaskFlow CI/CD pipeline. docs/jenkins-configuration.md lists the plugins and
// the three credentials this file expects.
pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 90, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }

    triggers {
        githubPush()
    }

    parameters {
        booleanParam(name: 'RUN_CLEANUP', defaultValue: false,
            description: 'After deploying, ask for approval and then DELETE TaskFlow from Kubernetes. Leave off to keep it running.')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '5',
            description: 'With RUN_CLEANUP: minutes to wait before asking for approval.')
        booleanParam(name: 'CLEANUP_DOCKER', defaultValue: false,
            description: 'With RUN_CLEANUP: also remove TaskFlow images from this machine.')
    }

    environment {
        IMAGE_TAG = "1.0.${BUILD_NUMBER}"
        COMPOSE_CI_PROJECT = 'taskflow-ci'
        PIP_DISABLE_PIP_VERSION_CHECK = '1'
        PIP_NO_CACHE_DIR = '1'
    }

    stages {
        stage('GitHub Checkout') {
            steps {
                deleteDir()
                script {
                    def source = checkout scm
                    env.GIT_BRANCH = source.GIT_BRANCH
                    env.GIT_COMMIT = source.GIT_COMMIT
                }
                sh '''
                    echo "Repository: $(git config --get remote.origin.url)"
                    echo "Branch:     $GIT_BRANCH"
                    git log -1 --format='Commit:     %H%nAuthor:     %an%nDate:       %ad%nMessage:    %s'
                    git status --short
                    test -f docker-compose.yml && test -d kubernetes
                    echo "Checkout verified"
                '''
            }
        }

        stage('Build') {
            failFast true
            parallel {
                stage('Build Task Service') {
                    agent {
                        docker {
                            image 'python:3.12-slim'
                            reuseNode true
                        }
                    }
                    steps {
                        dir('task-service') {
                            sh '''
                                python -m venv .venv
                                .venv/bin/pip install -r requirements-dev.txt
                                .venv/bin/pip check
                                .venv/bin/python -m compileall -q app tests
                            '''
                        }
                    }
                }
                stage('Build User Service') {
                    agent {
                        docker {
                            image 'python:3.12-slim'
                            reuseNode true
                        }
                    }
                    steps {
                        dir('user-service') {
                            sh '''
                                python -m venv .venv
                                .venv/bin/pip install -r requirements-dev.txt
                                .venv/bin/pip check
                                .venv/bin/python -m compileall -q app tests
                            '''
                        }
                    }
                }
                stage('Build Frontend') {
                    agent {
                        docker {
                            image 'node:22-alpine'
                            reuseNode true
                        }
                    }
                    steps {
                        // Plain HTML, CSS and JavaScript: nothing to compile, so check it.
                        sh '''
                            node --check frontend/src/app.js
                            test -s frontend/src/index.html && test -s frontend/src/styles.css
                        '''
                    }
                }
            }
        }

        stage('Unit Testing') {
            agent {
                docker {
                    image 'python:3.12-slim'
                    reuseNode true
                }
            }
            steps {
                // Both suites always run; the stage fails if either one failed.
                sh '''
                    mkdir -p reports
                    result=0
                    for service in user-service task-service; do
                        (cd "$service" && .venv/bin/python -m pytest -p no:cacheprovider \
                            -o junit_suite_name="$service" --junitxml="../reports/unit-$service.xml") || result=1
                    done
                    exit $result
                '''
            }
            post {
                always { junit testResults: 'reports/unit-*.xml', allowEmptyResults: true }
            }
        }

        stage('Docker Image Creation') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKERHUB_NAMESPACE', passwordVariable: 'DOCKERHUB_TOKEN')]) {
                    sh '''
                        # A private config folder, so the login never outlives this stage.
                        export DOCKER_CONFIG="$(mktemp -d)"
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                        echo "$DOCKERHUB_TOKEN" | docker login -u "$DOCKERHUB_NAMESPACE" --password-stdin
                        bash scripts/build-images.sh --push
                    '''
                }
            }
        }

        stage('Functional Testing') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'IMAGE_PREFIX', passwordVariable: 'UNUSED_TOKEN')]) {
                    sh 'bash scripts/run-functional-tests.sh'
                }
            }
            post {
                always {
                    junit testResults: 'reports/functional/*.xml', allowEmptyResults: true
                    archiveArtifacts artifacts: 'reports/functional/**', allowEmptyArchive: true
                }
            }
        }

        stage('Kubernetes Deployment') {
            steps {
                withCredentials([
                    file(credentialsId: 'minikube-kubeconfig', variable: 'KUBECONFIG'),
                    usernamePassword(credentialsId: 'taskflow-database',
                        usernameVariable: 'POSTGRES_USER', passwordVariable: 'POSTGRES_PASSWORD'),
                    usernamePassword(credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKERHUB_NAMESPACE', passwordVariable: 'UNUSED_TOKEN')
                ]) {
                    sh '''
                        kubectl get nodes
                        bash scripts/deploy.sh
                    '''
                }
            }
        }

        stage('Deployment Verification') {
            steps {
                withCredentials([file(credentialsId: 'minikube-kubeconfig', variable: 'KUBECONFIG')]) {
                    sh 'bash scripts/verify-deployment.sh'
                }
            }
        }

        stage('Cleanup') {
            // Off by default, so webhook builds always leave the application running.
            when { expression { params.RUN_CLEANUP } }
            steps {
                sleep time: params.CLEANUP_DELAY_MINUTES.toInteger(), unit: 'MINUTES'
                timeout(time: 30, unit: 'MINUTES') {
                    input message: 'Delete TaskFlow from Kubernetes? The page will stop working.', ok: 'Delete it'
                }
                withCredentials([
                    file(credentialsId: 'minikube-kubeconfig', variable: 'KUBECONFIG'),
                    usernamePassword(credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKERHUB_NAMESPACE', passwordVariable: 'UNUSED_TOKEN')
                ]) {
                    sh 'bash scripts/cleanup.sh --app'
                    script {
                        if (params.CLEANUP_DOCKER) {
                            sh 'bash scripts/cleanup.sh --docker'
                        }
                    }
                }
            }
        }
    }

    post {
        success { echo "TaskFlow ${env.IMAGE_TAG} passed every stage that ran." }
        failure { echo 'Pipeline failed. Open the first red stage and read the end of its log.' }
    }
}
