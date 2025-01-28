# AWS deployment

Build `model.tar.gz` with `python scripts/export_model.py runtime/model.tar.gz` after creating the runtime directory. Upload that archive to your S3 artifact bucket in the target region. Deploy the provided CloudFormation template using a compatible regional SageMaker TensorFlow Serving CPU image and an execution role with access to the model object and container image.

```sh
aws s3 cp runtime/model.tar.gz "s3://$ARTIFACT_BUCKET/driver-risk/model.tar.gz"
aws cloudformation deploy --stack-name driver-risk --template-file infra/stack.yaml \
  --parameter-overrides ModelDataUrl="s3://$ARTIFACT_BUCKET/driver-risk/model.tar.gz" \
  ServingImage="$SERVING_IMAGE" ExecutionRoleArn="$EXECUTION_ROLE_ARN"
aws cloudformation describe-stacks --stack-name driver-risk --query 'Stacks[0].Outputs'
```

Use the outputs for `RISK_BUCKET`, `RISK_QUEUE_URL` and `RISK_ENDPOINT` in the API and worker environments. Set `AWS_DEFAULT_REGION` to match. Run the same API and worker commands as the local demo. The worker calls TensorFlow Serving for batches of RGB crops. OpenCV and tracking run on the worker. Give the API permission to put/get job objects and send queue messages. Give the worker permission to get/put job objects, receive/delete messages, change visibility and invoke this endpoint. S3 ListBucket scoped to the jobs prefix allows missing-object probes to receive 404.

The endpoint starts with one billable instance. For a load test submit recordings at increasing concurrency, observe the queue depth, variant instance count and invocation latency, then allow the queue to drain. Delete the stack after testing to stop endpoint billing. The media and separately uploaded model are retained until explicitly removed.

To record the endpoint-only burst, run `PYTHONPATH=. python scripts/aws_burst.py --seconds 360 --concurrency 4 --output runtime/aws-burst` while the endpoint exists. The probe sends four crops per request and records real API latency, failures and current/desired capacity. Queue depth in this trace reflects independently submitted video jobs. A change in instance count must be observed before reporting a successful scaling test.
