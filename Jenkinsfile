// Same pipeline as .github/workflows/ci.yml, for Jenkins.
pipeline {
  agent any
  environment {
    AWS_REGION = 'ap-south-1'
    CLUSTER    = 'simforge'
    SERVICE    = 'simforge-api'
    ECR_REPO   = "${env.ECR_REGISTRY}/simforge-api"   // set in Jenkins global env
    IMAGE      = "${ECR_REPO}:${env.GIT_COMMIT}"
  }
  stages {
    stage('Test') {
      steps {
        sh '''
          python3 -m venv .venv && . .venv/bin/activate
          pip install -r requirements-dev.txt
          pytest -q
          shellcheck scripts/*.sh
        '''
      }
    }
    stage('Build & Push') {
      when { branch 'main' }
      steps {
        withCredentials([[$class: 'AmazonWebServicesCredentialsBinding', credentialsId: 'aws-simforge']]) {
          sh '''
            aws ecr get-login-password --region $AWS_REGION | docker login --username AWS --password-stdin $ECR_REGISTRY
            docker build -t $IMAGE .
            docker push $IMAGE
          '''
        }
      }
    }
    stage('Deploy') {
      when { branch 'main' }
      steps {
        withCredentials([[$class: 'AmazonWebServicesCredentialsBinding', credentialsId: 'aws-simforge']]) {
          sh 'bash scripts/deploy.sh'
        }
      }
    }
  }
  post { failure { echo 'Pipeline failed - ECS auto-rolled back if deploy stage was reached' } }
}
