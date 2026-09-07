output "cluster_name" {
  description = "EKS cluster name."
  value       = aws_eks_cluster.this.name
}

output "cluster_endpoint" {
  description = "EKS API server endpoint."
  value       = aws_eks_cluster.this.endpoint
}

output "kubectl_configure_command" {
  description = "Command to configure kubectl for the new cluster."
  value       = "aws eks update-kubeconfig --region ${var.aws_region} --name ${aws_eks_cluster.this.name}"
}

output "lambda_web_url" {
  description = "Public Lambda function URL serving the web app."
  value       = aws_lambda_function_url.web.function_url
}
