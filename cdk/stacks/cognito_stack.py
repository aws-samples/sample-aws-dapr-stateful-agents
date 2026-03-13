# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Amazon Cognito Stack - User Pool for API authentication
"""
from aws_cdk import (
    Stack,
    aws_cognito as cognito,
    RemovalPolicy,
    CfnOutput,
    Duration,
)
from constructs import Construct


class CognitoStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.user_pool = cognito.UserPool(
            self, "AgentUserPool",
            user_pool_name="dapr-agents-users",
            self_sign_up_enabled=False,
            sign_in_aliases=cognito.SignInAliases(email=True),
            password_policy=cognito.PasswordPolicy(
                min_length=8,
                require_lowercase=True,
                require_uppercase=True,
                require_digits=True,
                require_symbols=False,
            ),
            removal_policy=RemovalPolicy.DESTROY,
        )

        # Resource server for machine-to-machine auth
        resource_server = self.user_pool.add_resource_server(
            "AgentResourceServer",
            identifier="agents",
            scopes=[
                cognito.ResourceServerScope(
                    scope_name="tickets",
                    scope_description="Submit and read tickets",
                ),
            ],
        )

        # App client for API access (client_credentials flow)
        self.app_client = self.user_pool.add_client(
            "AgentApiClient",
            user_pool_client_name="agent-api-client",
            generate_secret=True,
            o_auth=cognito.OAuthSettings(
                flows=cognito.OAuthFlows(client_credentials=True),
                scopes=[
                    cognito.OAuthScope.resource_server(resource_server,
                        cognito.ResourceServerScope(scope_name="tickets",
                            scope_description="Submit and read tickets")),
                ],
            ),
            access_token_validity=Duration.hours(1),
        )

        # Domain for token endpoint
        self.user_pool.add_domain(
            "AgentDomain",
            cognito_domain=cognito.CognitoDomainOptions(
                domain_prefix="dapr-agents",
            ),
        )

        CfnOutput(self, "UserPoolId", value=self.user_pool.user_pool_id,
                  description="Cognito User Pool ID", export_name="AgentUserPoolId")
        CfnOutput(self, "UserPoolArn", value=self.user_pool.user_pool_arn,
                  description="Cognito User Pool ARN")
        CfnOutput(self, "AppClientId", value=self.app_client.user_pool_client_id,
                  description="Cognito App Client ID", export_name="AgentAppClientId")
        CfnOutput(self, "TokenUrl",
                  value=f"https://dapr-agents.auth.{self.region}.amazoncognito.com/oauth2/token",
                  description="Cognito Token URL")
