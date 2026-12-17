variable "name" {
  type = string
}

resource "terraform_data" "record" {
  input = var.name
}
