# Jenkins configuration

What the `Jenkinsfile` expects. Do this once Jenkins, the GitHub repository and Docker Hub are ready.

## On the Jenkins machine

Jenkins runs directly on the EC2 machine. Its user must be able to run `docker`, `docker compose`, `git`, `curl` and `kubectl`:

```bash
sudo usermod -aG docker jenkins && sudo systemctl restart jenkins
sudo -u jenkins docker ps && sudo -u jenkins docker compose version && sudo -u jenkins kubectl version --client
```

Being in the `docker` group is equivalent to having administrator rights on that machine, so only trusted people should be able to edit Jenkins jobs.

## Plugins

The suggested plugins (Pipeline, Git, GitHub, JUnit, Credentials Binding, Timestamper), plus **Docker Pipeline**.

## Credentials

**[JENKINS WEB INTERFACE]** Manage Jenkins, Credentials, System, Global credentials. The IDs must match exactly.

| ID | Kind | Value |
|---|---|---|
| `dockerhub-credentials` | Username with password | Docker Hub **username** (lower case, not your email) and an access token with Read & Write permission |
| `taskflow-database` | Username with password | `taskflow` and a database password you choose. Used on the first deployment |
| `minikube-kubeconfig` | Secret file | The file made below |

Create the kubeconfig file as the user who started Minikube:

```bash
kubectl config use-context minikube
kubectl config view --minify --flatten > ~/minikube-kubeconfig
```

It contains cluster administrator keys. Upload it to Jenkins, then delete it. Make a new one if you ever run `minikube delete`.

## Pipeline job

New Item, Pipeline. Tick **GitHub hook trigger for GITScm polling**. Choose **Pipeline script from SCM**, Git, your repository URL, branch `*/main`, script path `Jenkinsfile`.

The first run registers the build parameters and the webhook trigger, so start it by hand.

## Stages

| Stage | What it does | If it fails, look at |
|---|---|---|
| GitHub Checkout | Clones the code, prints repository, branch and commit | Repository URL, branch name |
| Build | Installs dependencies in Python and Node containers | `requirements.txt`, Docker access |
| Unit Testing | Pytest for both services, JUnit reports | The Test Result page |
| Docker Image Creation | Builds three images tagged `1.0.BUILD_NUMBER`, pushes them | `dockerhub-credentials` |
| Functional Testing | Starts a temporary copy and drives it with Selenium | Archived screenshots and `application.log` |
| Kubernetes Deployment | Deploys that tag, waits until ready | The events printed at the end |
| Deployment Verification | Pods, services, database, page | The `FAIL` line |
| Cleanup | Skipped unless `RUN_CLEANUP` is ticked, then waits and asks | |

A failed stage stops the pipeline, so untested code is never deployed. The images of a build that fails functional testing do stay on Docker Hub, because they are pushed first.

## Disk space

Images collect on the machine with every build. Check with `docker system df`. `scripts/cleanup.sh --docker` removes only TaskFlow's images.
