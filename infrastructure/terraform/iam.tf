data "aws_iam_policy_document" "server_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "server" {
  name               = "${var.name}-server"
  assume_role_policy = data.aws_iam_policy_document.server_trust.json
}

# Lets Systems Manager reach the server, in place of SSH.
resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.server.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# What the app needs from the role: picture files. The role is the whole server's, so the containers
# (see metadata_options in server.tf) also hold what the policy above gives the Systems Manager agent.
data "aws_iam_policy_document" "pictures" {
  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.this["pictures"].arn}/*"]
  }
}

resource "aws_iam_role_policy" "pictures" {
  name   = "pictures"
  role   = aws_iam_role.server.id
  policy = data.aws_iam_policy_document.pictures.json
}

# AmazonSSMManagedInstanceCore also allows ssm:GetParameter and ssm:GetParameters on every parameter, and the
# app's secrets are kept in Parameter Store. Nothing on the server reads them: Ansible looks them up on the computer
# that deploys and writes backend.env. So the role is refused, and a break-in through the app cannot fetch them.
# A Deny wins over the Allow.
data "aws_iam_policy_document" "no_parameters" {
  statement {
    effect    = "Deny"
    actions   = ["ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath", "ssm:DescribeParameters"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "no_parameters" {
  name   = "no-parameters"
  role   = aws_iam_role.server.id
  policy = data.aws_iam_policy_document.no_parameters.json
}

resource "aws_iam_instance_profile" "server" {
  name = "${var.name}-server"
  role = aws_iam_role.server.name
}
