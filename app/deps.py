from fastapi import Header


def require_api_version(api_version: str = Header(..., alias="api-version")) -> str:
    return api_version


