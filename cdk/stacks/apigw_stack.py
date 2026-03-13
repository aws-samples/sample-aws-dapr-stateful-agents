# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Amazon API Gateway Stack - HTTP API with Amazon Cognito JWT authorizer and AWS WAF
Backend NLB URL is configured post-deploy via scripts/configure-apigw.sh
"""
from aws_cdk import (
    Stack,
    aws_apigatewayv2 as apigwv2,
    aws_cognito as cognito,
    CfnOutput,
    Fn,
)
from constructs import Construct


class ApiGatewayStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        user_pool: cognito.IUserPool,
        user_pool_client_id: str,
        nlb_url: str = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Use provided NLB URL or a valid placeholder
        backend_url = nlb_url or "http://example.com"

        # HTTP API
        # NOTE: Access logging not configured for sample simplicity. Enable for production.
        self.http_api = apigwv2.CfnApi(
            self, "AgentHttpApi",
            name="dapr-agents-api",
            protocol_type="HTTP",
            cors_configuration=apigwv2.CfnApi.CorsProperty(
                allow_methods=["GET", "POST", "OPTIONS"],
                # NOTE: allow_origins=["*"] for sample simplicity. Restrict for production.
                allow_origins=["*"],
                allow_headers=["Authorization", "Content-Type"],
            ),
        )

        # Cognito JWT Authorizer
        self.authorizer = apigwv2.CfnAuthorizer(
            self, "CognitoAuthorizer",
            api_id=self.http_api.ref,
            authorizer_type="JWT",
            name="cognito-jwt",
            identity_source=["$request.header.Authorization"],
            jwt_configuration=apigwv2.CfnAuthorizer.JWTConfigurationProperty(
                audience=[user_pool_client_id],
                issuer=f"https://cognito-idp.{self.region}.amazonaws.com/{user_pool.user_pool_id}",
            ),
        )

        # Integration for health (direct path)
        health_integration = apigwv2.CfnIntegration(
            self, "HealthIntegration",
            api_id=self.http_api.ref,
            integration_type="HTTP_PROXY",
            integration_method="GET",
            integration_uri=backend_url + "/health",
            payload_format_version="1.0",
        )

        # Integration for proxy routes (path forwarding)
        self.integration = apigwv2.CfnIntegration(
            self, "NlbIntegration",
            api_id=self.http_api.ref,
            integration_type="HTTP_PROXY",
            integration_method="ANY",
            integration_uri=backend_url + "/{proxy}",
            payload_format_version="1.0",
        )

        # Health route (no auth)
        apigwv2.CfnRoute(
            self, "HealthRoute",
            api_id=self.http_api.ref,
            route_key="GET /health",
            target=f"integrations/{health_integration.ref}",
        )

        # Catch-all proxy route for authenticated endpoints
        apigwv2.CfnRoute(
            self, "ProxyRoute",
            api_id=self.http_api.ref,
            route_key="ANY /{proxy+}",
            target=f"integrations/{self.integration.ref}",
            authorization_type="JWT",
            authorizer_id=self.authorizer.ref,
        )

        # Use $default stage (no path prefix in URL)
        self.stage = apigwv2.CfnStage(
            self, "DefaultStage",
            api_id=self.http_api.ref,
            stage_name="$default",
            auto_deploy=True,
        )

        # Note: WAF WebACL association requires REST API or ALB.
        # HTTP APIs (API Gateway v2) don't support direct WAF association.
        # For production, put CloudFront in front and attach WAF there.

        CfnOutput(self, "ApiUrl",
                  value=Fn.join("", ["https://", self.http_api.ref,
                                     ".execute-api.", self.region, ".amazonaws.com"]),
                  description="API Gateway endpoint URL",
                  export_name="AgentApiUrl")
        CfnOutput(self, "ApiId",
                  value=self.http_api.ref,
                  description="API Gateway ID",
                  export_name="AgentApiId")
        CfnOutput(self, "IntegrationId",
                  value=self.integration.ref,
                  description="Integration ID for NLB backend update")
