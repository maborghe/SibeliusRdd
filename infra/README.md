# Sample EKS cluster

This Terraform configuration creates a small EKS cluster with one managed worker
node. It also creates an AWS Lambda function that serves the static app from
`../web/index.html` over a public Lambda function URL (see the `lambda_web_url`
output).

The nginx workload runs as plain Kubernetes manifests under [`k8s/`](k8s/)
rather than through Terraform.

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

Deploy the nginx workload:

```sh
kubectl apply -f k8s/nginx-deployment.yaml -f k8s/nginx-service.yaml
```

Turn off nodes

```sh
aws eks update-nodegroup-config \
  --cluster-name sample-eks \
  --nodegroup-name sample-eks-nodes \
  --scaling-config minSize=0,maxSize=0,desiredSize=0
```

Destroy the resources when finished:

```sh
terraform destroy
```
