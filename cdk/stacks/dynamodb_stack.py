# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
DynamoDB Stack - State tables for agent state and conversation history
"""
from aws_cdk import (
    Stack,
    aws_dynamodb as dynamodb,
    aws_kms as kms,
    RemovalPolicy,
    CfnOutput,
)
from constructs import Construct


class DynamoDBStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # NOTE: Using AWS_MANAGED encryption for simplicity.
        # For production with stricter compliance, use CUSTOMER_MANAGED with KMS key.
        self.state_table = dynamodb.Table(
            self, "AgentStateTable",
            table_name="agent-state",
            partition_key=dynamodb.Attribute(name="key", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery=True,
            encryption=dynamodb.TableEncryption.AWS_MANAGED,
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.conversation_table = dynamodb.Table(
            self, "ConversationHistoryTable",
            table_name="conversation-history",
            partition_key=dynamodb.Attribute(name="user_id", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="session_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            point_in_time_recovery=True,
            encryption=dynamodb.TableEncryption.AWS_MANAGED,
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.conversation_table.add_global_secondary_index(
            index_name="SessionIndex",
            partition_key=dynamodb.Attribute(name="session_id", type=dynamodb.AttributeType.STRING),
            projection_type=dynamodb.ProjectionType.ALL,
        )

        CfnOutput(self, "StateTableName", value=self.state_table.table_name,
                  description="DynamoDB state table name", export_name="AgentStateTableName")
        CfnOutput(self, "StateTableArn", value=self.state_table.table_arn,
                  description="DynamoDB state table ARN")
