SHELL := /bin/bash
PYTHONPATH := src

.PHONY: test compile lint validate build deploy

test:
	PYTHONPATH=$(PYTHONPATH) python -m unittest discover -s tests -v

compile:
	python -m compileall -q src tests tools

lint:
	ruff check src tests tools
	cfn-lint template.yaml

validate:
	sam validate --lint

build:
	sam build

deploy:
	sam deploy --guided --capabilities CAPABILITY_IAM
