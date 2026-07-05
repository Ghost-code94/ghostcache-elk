.PHONY: init fmt validate dashboards plan apply destroy

init:
	terraform init

fmt:
	terraform fmt -recursive

validate:
	terraform validate

dashboards:
	python3 scripts/generate-dashboards.py

plan:
	terraform plan

apply:
	terraform apply

destroy:
	terraform destroy
