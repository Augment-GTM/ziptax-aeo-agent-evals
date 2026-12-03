# zip.tax reference facts

The judge checks what each answer says about zip.tax against this file only.
Anything not covered here is marked "not_in_reference", so add or correct facts
here to make the accuracy check sharper.

The entries below were collected from pages the agents opened. Product and pricing were
re-checked against zip.tax/pricing on 2026-12-03. Nobody at zip.tax has confirmed them yet,
so correct anything wrong here before relying on the accuracy numbers.

## Product
- Sales tax API. Rates can be looked up by street address, ZIP code or lat/long.
- It is more than a rate lookup: every plan includes US and Canadian rates and calculation,
  nexus tracking with economic thresholds, product rules, and merchant management.
- It does not file returns or register a business with states itself. Pro includes a
  TaxCloud compliance integration.

## Pricing (from zip.tax/pricing)
- Starter: free, 100 API calls per month, 10 requests per minute.
- Pro: from $39 per month, 1,500 to 250,000 calls per month, 500 requests per minute.
- Pro overage: $0.0325 per call beyond the selected tier.
- Enterprise: custom pricing.
- Event webhooks add-on: $199 per month, included in Enterprise.
- Yearly billing is roughly 15% cheaper than monthly.

## Developer resources
- Docs index for agents: https://docs.zip.tax/llms.txt
- OpenAPI spec: https://docs.zip.tax/openapi.json and https://docs.zip.tax/openapi.yaml
- MCP server: https://mcp.zip-tax.com/ (authenticated with an X-API-KEY header)
- SDKs: Node (`@ziptax/node-sdk`), Python (`ziptax-sdk` on PyPI, beta), Go.
