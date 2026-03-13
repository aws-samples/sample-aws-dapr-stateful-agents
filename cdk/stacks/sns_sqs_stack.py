# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
SNS/SQS Stack - Pub/Sub messaging for agent events
"""
from aws_cdk import (
    Stack,
    aws_sns as sns,
    aws_sqs as sqs,
    aws_kms as kms,
    aws_sns_subscriptions as subscriptions,
    Duration,
    CfnOutput,
)
from constructs import Construct


class SnsSqsStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Create KMS key for encryption (in same stack to avoid cyclic deps)
        self.encryption_key = kms.Key(
            self, "AgentEncryptionKey",
            description="KMS key for agent services encryption",
            enable_key_rotation=True,
        )
        self.encryption_key.add_alias("alias/dapr-agents")

        self.topic = sns.Topic(
            self, "AgentEventsTopic",
            topic_name="agent-events",
            display_name="Dapr Agent Events Topic",
            master_key=self.encryption_key,
        )

        # NOTE: Using SQS_MANAGED encryption to avoid circular dependency with SNS subscription.
        # For production with KMS CMK, create the KMS key in a separate stack.
        self.dlq = sqs.Queue(
            self, "AgentEventsDLQ",
            queue_name="agent-events-dlq",
            retention_period=Duration.days(14),
            visibility_timeout=Duration.seconds(300),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
        )

        self.queue = sqs.Queue(
            self, "AgentEventsQueue",
            queue_name="agent-events-queue",
            visibility_timeout=Duration.seconds(300),
            receive_message_wait_time=Duration.seconds(20),
            encryption=sqs.QueueEncryption.SQS_MANAGED,
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=3,
                queue=self.dlq,
            ),
        )

        self.topic.add_subscription(
            subscriptions.SqsSubscription(self.queue, raw_message_delivery=True)
        )

        CfnOutput(self, "TopicArn", value=self.topic.topic_arn,
                  description="SNS topic ARN", export_name="AgentEventsTopicArn")
        CfnOutput(self, "QueueUrl", value=self.queue.queue_url,
                  description="SQS queue URL", export_name="AgentEventsQueueUrl")
        CfnOutput(self, "QueueArn", value=self.queue.queue_arn,
                  description="SQS queue ARN")
