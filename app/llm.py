from functools import lru_cache

from langchain_aws import ChatBedrockConverse

from .config import settings


@lru_cache
def get_llm() -> ChatBedrockConverse:
    # Credentials are resolved by boto3's default chain (env, profile, IAM role).
    return ChatBedrockConverse(
        model=settings.bedrock_model_id,
        region_name=settings.aws_region,
        temperature=0,
        max_tokens=3000,
    )
