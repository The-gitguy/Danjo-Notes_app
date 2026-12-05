
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        IMAGE_NAME = 'alexthwane/django-notes-app'
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm

                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short=7 HEAD',
                        returnStdout: true
                    ).trim()

                    echo "Building image: ${env.IMAGE_NAME}:${env.IMAGE_TAG}"
                }
            }
        }

        stage('Build') {
            steps {
                sh '''
                    docker build --pull \
                      -t "$IMAGE_NAME:$IMAGE_TAG" .
                '''
            }
        }

        stage('Test') {
            steps {
                sh '''
                    docker run --rm \
                      --entrypoint python \
                      -e DJANGO_SETTINGS_MODULE=notesapp.test_settings \
                      "$IMAGE_NAME:$IMAGE_TAG" \
                      manage.py test
                '''
            }
        }

        stage('Trivy Scan') {
            steps {
                sh '''
                    trivy image \
                    --ignore-unfixed \
                    --exit-code 1 \
                    --severity HIGH,CRITICAL \
                    "$IMAGE_NAME:$IMAGE_TAG"
                '''
            }
        }

        stage('Push to Docker Hub') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-creds',
                        usernameVariable: 'DOCKERHUB_USER',
                        passwordVariable: 'DOCKERHUB_TOKEN'
                    )
                ]) {
                    sh '''
                        set +x
                        set -e

                        printf '%s' "$DOCKERHUB_TOKEN" |
                          docker login \
                            --username "$DOCKERHUB_USER" \
                            --password-stdin

                        docker push "$IMAGE_NAME:$IMAGE_TAG"

                        docker logout
                    '''
                }
            }
        }

        
stage('Deploy') {
    steps {
        withCredentials([
            usernamePassword(
                credentialsId: 'dockerhub-creds',
                usernameVariable: 'DOCKERHUB_USER',
                passwordVariable: 'DOCKERHUB_TOKEN'
            ),
            file(
                credentialsId: 'django-env',
                variable: 'APP_ENV_FILE'
            )
        ]) {
            sh '''
                set +x
                set -e
                umask 077

                cp "$APP_ENV_FILE" .env

                cleanup() {
                    rm -f .env
                    docker logout || true
                }
                trap cleanup EXIT

                printf '%s' "$DOCKERHUB_TOKEN" |
                  docker login \
                    --username "$DOCKERHUB_USER" \
                    --password-stdin

                # Capture the currently running image tag
                PREVIOUS_IMAGE=$(docker inspect \
                  --format='{{.Config.Image}}' notes-web)

                case "$PREVIOUS_IMAGE" in
                    "$IMAGE_NAME":*) ;;
                    *)
                        echo "ERROR: Cannot identify previous image: $PREVIOUS_IMAGE"
                        exit 1
                        ;;
                esac

                PREVIOUS_TAG="${PREVIOUS_IMAGE##*:}"
                NEW_TAG="$IMAGE_TAG"

                echo "Previous release: $PREVIOUS_TAG"
                echo "New release: $NEW_TAG"

                # Rollback function
                rollback() {
                    echo "Rolling back to $PREVIOUS_TAG"

                    export IMAGE_TAG="$PREVIOUS_TAG"

                    if ! docker compose pull web; then
                        echo "ERROR: Could not pull previous image"
                        return 1
                    fi

                    if ! docker compose up -d --no-build; then
                        echo "ERROR: Rollback deployment failed"
                        return 1
                    fi

                    attempt=1

                    while [ "$attempt" -le 12 ]; do
                        if curl -fsS http://localhost/ >/dev/null; then
                            echo "Rollback successful. Previous version is healthy."
                            return 0
                        fi

                        echo "Waiting for previous version: attempt $attempt/12"
                        sleep 5
                        attempt=$((attempt + 1))
                    done

                    echo "ERROR: Previous version is not healthy"
                    return 1
                }

                # Deploy new release
                if ! {
                    docker compose pull web &&
                    docker compose build nginx &&
                    docker compose up -d --no-build
                }; then
                    echo "ERROR: Deployment command failed"

                    if rollback; then
                        echo "Previous release restored successfully"
                    else
                        echo "CRITICAL: Automatic rollback failed"
                    fi

                    exit 1
                fi

                # Verify new release
                HEALTHY=false
                attempt=1

                while [ "$attempt" -le 12 ]; do
                    if curl -fsS http://localhost/rollback-test-fail >/dev/null; then
                        HEALTHY=true
                        break
                    fi

                    echo "Waiting for new release: attempt $attempt/12"
                    sleep 5
                    attempt=$((attempt + 1))
                done

                if [ "$HEALTHY" != true ]; then
                    echo "ERROR: New release failed health check"

                    if rollback; then
                        echo "Previous release restored successfully"
                    else
                        echo "CRITICAL: Automatic rollback failed"
                    fi

                    exit 1
                fi

                echo "New release $NEW_TAG deployed successfully"

                docker compose ps
            '''
            }
            }
        }
    }


    post {
        success {
            echo 'CI/CD pipeline completed successfully!'
        }

        failure {
            echo 'Pipeline failed. Check the failed stage logs.'
        }
    }
}
