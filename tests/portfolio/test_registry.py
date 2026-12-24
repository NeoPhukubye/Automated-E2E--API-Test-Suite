"""Keep the registry in step with GitHub so that new projects cannot go untested."""

import os

import allure
import pytest
import requests

from portfolio.registry import Registry

pytestmark = [pytest.mark.portfolio, pytest.mark.external]


@allure.feature("Portfolio")
@allure.story("Registry")
def test_registry_covers_every_public_repo(registry: Registry) -> None:
    token = os.getenv("GITHUB_TOKEN")
    response = requests.get(
        f"https://api.github.com/users/{registry.owner}/repos",
        params={"per_page": "100", "type": "owner"},
        headers={"Authorization": f"Bearer {token}"} if token else {},
        timeout=30,
    )
    response.raise_for_status()
    assert "next" not in response.links, "more than 100 repositories: add pagination"
    public = {r["name"] for r in response.json() if not (r["fork"] or r["private"] or r["archived"])}

    assert not public - registry.known_repos, "repositories missing from portfolio/targets.yaml"
    assert not registry.known_repos - public, "portfolio/targets.yaml lists repositories that no longer exist"
