# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
KMS Stack - Shared encryption key for all services
"""
from aws_cdk import (
    Stack,
    aws_kms as kms,
    RemovalPolicy,
    CfnOutput,
)
from constructs import Construct


class KmsStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.key = kms.Key(
            self,
            "AgentEncryptionKey",
            description="Shared KMS key for Dapr agent services",
            enable_key_rotation=True,
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.key.add_alias("alias/dapr-agents")

        CfnOutput(
            self, "KeyArn",
            value=self.key.key_arn,
            description="KMS key ARN",
            export_name="AgentEncryptionKeyArn",
        )
