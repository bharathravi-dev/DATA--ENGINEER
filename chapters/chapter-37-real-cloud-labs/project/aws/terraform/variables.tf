variable "region" {
  description = "Mumbai is closest for India; any region works. Prices differ a little by region."
  type        = string
  default     = "ap-south-1"
}

variable "owner" {
  type    = string
  default = "student"
}

variable "alert_email" {
  description = "Budget alerts go here. Pass with -var or TF_VAR_alert_email; never commit it."
  type        = string
}

variable "monthly_budget_usd" {
  type    = number
  default = 5
}

variable "enable_redshift" {
  description = "Optional Redshift Serverless step. Off by default: it is the most expensive part of this lab."
  type        = bool
  default     = false
}

variable "redshift_base_rpu" {
  description = "4 is the smallest base capacity Redshift Serverless offers (where available). 8 elsewhere."
  type        = number
  default     = 4
}
