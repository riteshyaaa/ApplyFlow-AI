"""Generate workflow, processing and productivity contracts from FastAPI schemas.

Keep the existing Phase 1 contract/hook names stable. The root OpenAPI document
references just these new paths; regenerate this fragment and Orval together.
"""
import json
from pathlib import Path

from backend.app.main import create_app


def export():
    schema = create_app().openapi()
    schema["paths"] = {
        key: value
        for key, value in schema["paths"].items()
        if key.startswith(
            (
                "/api/v1/runs",
                "/api/v1/resumes",
                "/api/v1/capabilities",
                "/api/v1/applications",
                "/api/v1/dashboard",
                "/api/v1/reliability-lab",
            )
        )
    }
    # Export only the transitive schema dependencies of workflow paths. Copying
    # the full runtime schema would duplicate unrelated Phase 1 client entities.
    components = schema["components"]["schemas"]
    body = schema["paths"]["/api/v1/runs"]["post"]["requestBody"]["content"]["application/json"]
    if "anyOf" in body["schema"]:
        components["WorkflowRequest"] = body["schema"]
        body["schema"] = {"$ref": "#/components/schemas/WorkflowRequest"}
    required = set()

    def visit(value):
        if isinstance(value, dict):
            reference = value.get("$ref", "")
            prefix = "#/components/schemas/"
            if reference.startswith(prefix):
                name = reference[len(prefix):]
                if name not in required:
                    required.add(name)
                    visit(components[name])
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(schema["paths"])
    schema["components"]["schemas"] = {name: components[name] for name in sorted(required)}
    Path("lib/api-spec/workflows.generated.json").write_text(json.dumps(schema, indent=2) + "\n")


if __name__ == "__main__":
    export()
