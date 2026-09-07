# Sample EKS cluster

This Terraform configuration creates a small EKS cluster with one managed worker
node and deploys one internal nginx pod. It also creates an AWS Lambda function
that serves the static app from `../web/index.html` over a public Lambda
function URL (see the `lambda_web_url` output).

## Usage

From this directory, with AWS credentials available through the AWS CLI or
environment:

```sh
terraform init
terraform plan
terraform apply
```

Configure kubectl using the output command:

```sh
aws eks update-kubeconfig --region eu-west-1 --name sample-eks
kubectl get pods
```

Destroy the resources when finished:

```sh
terraform destroy
```
