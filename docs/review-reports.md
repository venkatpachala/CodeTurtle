# Reading reports

A Markdown report opens with the decision and completeness. A confirmed scoped finding can coexist with an incomplete overall review. The synthetic [demo report](examples/demo-review.md) shows this case. For each finding, compare BASE and HEAD under the reported trigger and inspect the cited source. Advisories and unresolved investigations are separate.

```sh
codeturtle review --base main --head HEAD --format json --output review.json
jq '{decision: .policy.review_disposition, findings: .product_findings, unresolved}' review.json
codeturtle report --input review.json --output review.md
```

| JSON field | Contents |
|---|---|
| `schema_version` | Report contract version |
| `target` | Revision pins and diff identity |
| `policy` | Review disposition and reasons |
| `inspection`, `health` | Scope and completeness |
| `product_findings`, `advisories` | Findings and scoped conditional concerns |
| `finding_verifications` | Independent verification outcomes |
| `unresolved`, `investigations` | Outstanding questions and evidence |
| `source_observations` | Source text and authenticated location metadata |

The [JSON excerpt](examples/review-excerpt.json) is a projection from a separate run of the same synthetic case. Use a complete JSON report as input to `codeturtle report`. Artifacts can contain repository source.
