# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
EKS Stack - VPC and EKS Cluster for Dapr Agents
"""
from aws_cdk import (
    Stack,
    aws_ec2 as ec2,
    aws_eks as eks,
    aws_iam as iam,
    CfnOutput,
    CfnJson,
)
import aws_cdk as cdk
from constructs import Construct

class EksStack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Create VPC for EKS cluster
        self.vpc = ec2.Vpc(
            self,
            "DaprAgentsVpc",
            max_azs=2,
            nat_gateways=1,  # Cost optimization: single NAT gateway
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24
                ),
                ec2.SubnetConfiguration(
                    name="Private",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24
                )
            ]
        )

        # Create EKS cluster admin role
        cluster_admin_role = iam.Role(
            self,
            "ClusterAdminRole",
            assumed_by=iam.AccountRootPrincipal(),
            description="Admin role for EKS cluster"
        )

        # Create EKS cluster
        self.cluster = eks.Cluster(
            self,
            "DaprAgentsCluster",
            version=eks.KubernetesVersion.V1_28,
            vpc=self.vpc,
            vpc_subnets=[ec2.SubnetSelection(subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS)],
            default_capacity=0,  # We'll add managed node group separately
            masters_role=cluster_admin_role,
            cluster_logging=[
                eks.ClusterLoggingTypes.API,
                eks.ClusterLoggingTypes.AUDIT,
                eks.ClusterLoggingTypes.AUTHENTICATOR,
            ]
        )

        # Add managed node group
        self.node_group = self.cluster.add_nodegroup_capacity(
            "AgentNodeGroup",
            instance_types=[ec2.InstanceType("t3.medium")],
            min_size=2,
            max_size=4,
            desired_size=2,
            disk_size=20,
            labels={
                "role": "agent",
                "environment": "dev"
            },
            tags={
                "Name": "dapr-agent-node",
                "k8s.io/cluster-autoscaler/enabled": "true"
            }
        )

        # Create IRSA role for EBS CSI driver
        ebs_conditions = cdk.CfnJson(
            self, "EbsCsiOidcConditions",
            value={
                f"{self.cluster.cluster_open_id_connect_issuer}:sub":
                    "system:serviceaccount:kube-system:ebs-csi-controller-sa",
                f"{self.cluster.cluster_open_id_connect_issuer}:aud":
                    "sts.amazonaws.com",
            },
        )
        ebs_csi_role = iam.Role(
            self, "EbsCsiRole",
            assumed_by=iam.FederatedPrincipal(
                self.cluster.open_id_connect_provider.open_id_connect_provider_arn,
                conditions={"StringEquals": ebs_conditions},
                assume_role_action="sts:AssumeRoleWithWebIdentity",
            ),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name(
                    "service-role/AmazonEBSCSIDriverPolicy"
                )
            ],
            description="IRSA role for EBS CSI driver"
        )

        # Install EBS CSI driver addon (required for Dapr PVC provisioning)
        ebs_csi_addon = eks.CfnAddon(
            self,
            "EbsCsiAddon",
            cluster_name=self.cluster.cluster_name,
            addon_name="aws-ebs-csi-driver",
            service_account_role_arn=ebs_csi_role.role_arn,
        )
        ebs_csi_addon.node.add_dependency(self.node_group)

        # Create namespace for agents
        self.agents_namespace = self.cluster.add_manifest(
            "AgentsNamespace",
            {
                "apiVersion": "v1",
                "kind": "Namespace",
                "metadata": {
                    "name": "agents",
                    "labels": {
                        "name": "agents",
                        "dapr.io/enabled": "true"
                    }
                }
            }
        )

        # Create IRSA service account using CfnJson to avoid OIDC token resolution issue
        oidc_provider = self.cluster.open_id_connect_provider

        agent_conditions = cdk.CfnJson(
            self, "AgentOidcConditions",
            value={
                f"{self.cluster.cluster_open_id_connect_issuer}:sub":
                    "system:serviceaccount:agents:agent-sa",
                f"{self.cluster.cluster_open_id_connect_issuer}:aud":
                    "sts.amazonaws.com",
            },
        )

        self.agent_role = iam.Role(
            self, "AgentServiceAccountRole",
            assumed_by=iam.FederatedPrincipal(
                oidc_provider.open_id_connect_provider_arn,
                conditions={"StringEquals": agent_conditions},
                assume_role_action="sts:AssumeRoleWithWebIdentity",
            ),
            description="IRSA role for agent pods",
        )

        # Create the K8s service account manifest
        self.agent_sa_manifest = self.cluster.add_manifest(
            "AgentServiceAccount",
            {
                "apiVersion": "v1",
                "kind": "ServiceAccount",
                "metadata": {
                    "name": "agent-sa",
                    "namespace": "agents",
                    "annotations": {
                        "eks.amazonaws.com/role-arn": self.agent_role.role_arn,
                    },
                },
            },
        )
        self.agent_sa_manifest.node.add_dependency(self.agents_namespace)

        # Outputs
        CfnOutput(
            self,
            "ClusterName",
            value=self.cluster.cluster_name,
            description="EKS cluster name",
            export_name="DaprAgentsClusterName"
        )

        CfnOutput(
            self,
            "ClusterArn",
            value=self.cluster.cluster_arn,
            description="EKS cluster ARN"
        )

        CfnOutput(
            self,
            "KubectlRoleArn",
            value=self.cluster.kubectl_role.role_arn,
            description="IAM role ARN for kubectl access"
        )

        CfnOutput(
            self,
            "ConfigCommand",
            value=f"aws eks update-kubeconfig --name {self.cluster.cluster_name} --region {self.region}",
            description="Command to configure kubectl"
        )
