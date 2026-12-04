// GestureIT continuous delivery on Jenkins.
//
// GitHub Actions does CI: test, build, scan, and push ghcr.io/jelza04/gestureit:<commit>.
// GitHub's cloud machines cannot reach the Kubernetes cluster on this PC, but Jenkins runs
// here, so Jenkins does CD: wait for that image, deploy it, smoke-test it, roll back on failure.
//
// checkout -> wait for CI image -> validate manifests -> deploy -> smoke test   (failure: rollback)
pipeline {
  agent any

  options {
    skipDefaultCheckout()
    timestamps()
    ansiColor('xterm')
    timeout(time: 40, unit: 'MINUTES')
    disableConcurrentBuilds()                 // two deploys at once would fight over one Deployment
    buildDiscarder(logRotator(numToKeepStr: '20'))
  }

  triggers {
    pollSCM('H/2 * * * *')                    // GitHub can't call localhost, so Jenkins checks every 2 min
  }

  environment {
    IMAGE = 'ghcr.io/jelza04/gestureit'
    NS    = 'gestureit-dev'
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
        script { env.SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim() }
        sh 'git log -1 --pretty="commit %h by %an: %s"'
      }
    }

    stage('Wait for CI image') {
      steps {
        // GitHub Actions needs about 3-8 minutes to test, build, scan and push this commit's image
        sh '''
          for i in $(seq 1 50); do
            if docker manifest inspect "$IMAGE:$SHA" > /dev/null 2>&1; then
              echo "Image ready: $IMAGE:$SHA"; exit 0
            fi
            echo "Waiting for GitHub Actions to publish $IMAGE:$SHA ($i/50)"
            sleep 30
          done
          echo "No image after 25 minutes. Check the Actions tab: did the ci run fail?"
          exit 1
        '''
      }
    }

    stage('Validate manifests') {
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          sh '''
            # deploy exactly the image CI built for this commit
            sed -i "s/newTag: .*/newTag: $SHA/" k8s/overlays/dev/kustomization.yaml
            kubectl kustomize k8s/overlays/dev | grep "image:"
            kubectl apply -k k8s/overlays/dev --dry-run=server
          '''
        }
      }
    }

    stage('Deploy') {
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          script { env.DEPLOYED = 'true' }
          sh '''
            kubectl apply -k k8s/overlays/dev
            kubectl -n "$NS" rollout status deploy/gestureit --timeout=10m
          '''
        }
      }
    }

    stage('Smoke test') {
      steps {
        withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
          sh '''
            kubectl -n "$NS" exec deploy/gestureit -- python -c "
import json, urllib.request
health = json.load(urllib.request.urlopen('http://127.0.0.1:8000/api/health'))
status = json.load(urllib.request.urlopen('http://127.0.0.1:8000/api/status'))
assert health == {'ok': True}, health
assert status['camera_source'] == 'browser', status
print('Smoke test passed:', health, 'camera_source =', status['camera_source'])
"
            echo "Running image:"
            kubectl -n "$NS" get deploy gestureit -o jsonpath="{.spec.template.spec.containers[0].image}"; echo
          '''
        }
      }
    }
  }

  post {
    failure {
      script {
        if (env.DEPLOYED == 'true') {
          withCredentials([file(credentialsId: 'kubeconfig', variable: 'KUBECONFIG')]) {
            echo 'Deploy or smoke test failed: rolling back to the previous version'
            sh 'kubectl -n "$NS" rollout undo deploy/gestureit && kubectl -n "$NS" rollout status deploy/gestureit --timeout=10m'
          }
        }
      }
    }
    success {
      echo "GestureIT ${env.SHA} is live in ${env.NS}"
    }
  }
}
