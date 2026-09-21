# Shared capture contract

`crawler.crawl` is the executable specialist method, invoked by the single
marketplace orchestrator. It returns `Page` dataclasses plus structured policy,
coverage and rendering records. No specialist should re-crawl a report replay.

| Record | Meaning |
|---|---|
| `url`, `final_url`, `redirects` | Requested URL, last destination, ordered status/location hops |
| `captured_at`, `capture_id` | UTC capture time and run capture identifier |
| `raw_content_hash` | SHA-256 of captured response bytes before character decoding |
| `content_hash` | SHA-256 of stored decoded HTML encoded as UTF-8 |
| `raw_html`, `visible_text_raw` | Captured HTML and deterministic extraction profile |
| `rendered_html`, `visible_text_rendered` | Optional observed DOM and innerText in the offline profile |
| `canonical_url` | Source hint only; never permission to merge query variants |
| `crawl_depth`, `discovered_from`, `discovery_path` | Bounded path from the supplied entry URL |
| `links` | Exact destination, label, link index, external/safe-follow flags |
| `structured_data`, `headings` | Parsed observed JSON-LD and heading text |
| `extraction_status` | `observed`, `blocked`, `unknown`, or `not_tested` |
| `render_observations` | Offline viewport, form labels, six keyboard stops, mobile overflow, overlays and limitations |
| `screenshot` | Optional desktop JPEG data URL from the same stored page rendering |

The orchestrator assigns content-addressed artifact IDs before specialist
analysis. Hashes allow byte identity/replay, not truth verification. Link indices
are explicitly indices; no inaccurate generated CSS selector is asserted.

## Limits and cancellation

- Default 25 pages; configurable 1–100. Attempts, including failed/blocked
  attempts, consume the page budget. Default depth 3, maximum 5; frontier 500.
- One connection at a time, minimum 250ms between requests to a hostname.
  Observed robots crawl-delay can increase that interval. No automatic retries.
- Up to 5 redirects per request. Each destination is independently checked.
- 1 MiB response-body limit, at most 16 MiB retained raw capture bytes. The
  last fetched response is omitted if it exceeds remaining retained capacity.
  Parsing/artifact/browser memory is additional bounded working memory; there
  is no claim of an OS-enforced process memory quota.
- Identity transfer encoding requested; compressed responses are declined.
- Default 8s socket timeout with every socket read (including status/headers)
  guarded by the shared monotonic deadline. DNS waits at most 3s. At most four
  daemon OS DNS calls may remain pending process-wide because OS DNS lookup
  itself is not cancellable.
- Default total budget 180s with 15s reserved for reporting. Upper total budget
  240s. The orchestrator uses `AuditBudget.check()` before work; the transport
  returns an error and the crawl retains captured pages when time expires.
- Optional rendering chooses homepage, pages with small raw extractions and
  task destinations, at most 3 pages. One disposable browser subprocess has a
  maximum 25s deadline and is checked every 250ms for cancellation. It is killed
  with its process tree on timeout/cancellation. Browser DOM output is capped
  at 1 MiB and extracted text at 200,000 characters per page.

## Public network boundary

`shared/network_policy.py` rejects malformed schemes, credentials, scoped hosts,
local/metadata hostnames and nonstandard ports. DNS validates every resolved
address; any non-public, loopback, private, link-local, reserved, multicast,
IPv4-mapped, NAT64 or transition address rejects the whole destination.
`shared/http_client.py` connects a socket directly to the validated numeric
address. No second resolver lookup occurs during connection; HTTPS uses normal
certificate validation and the original hostname for SNI. The client never
loads environment proxies, cookies or HTTP credentials. Redirects repeat checks.

GET/HEAD are the only transport methods. The crawler additionally excludes
authentication/action URLs, obeys robots at redirect destinations, skips
external task handoffs and stops on detected authentication/challenge pages.
These conservative URL heuristics cannot establish the semantics of every
server endpoint; a malicious site could give state-changing semantics to a
normal-looking GET. Audits therefore stay within bounded public navigation.

Robots policy is cached per origin: 200 plain-text rules are observed; 404/410
are absent; 401/403 are blocked; network failures, 5xx, HTML impostor responses
and truncated policy bodies are unknown and stop content inspection. Longest
matching path wins, allow wins ties, user-agent-specific groups take precedence.

## Offline browser profile

Rendering only receives stored HTML; URL-only `render_page` is refused. It does
not navigate to the audited website. Playwright contexts have offline mode,
service workers blocked, all routes aborted, WebSockets closed, no downloads
and no permissions. An initial CSP allows captured inline JavaScript/style and
data images but denies external scripts, styles, media, frames, connection APIs
and form actions. Browser resolver/proxy restrictions and disabled background
features provide defense in depth. No audited-page click or form submit occurs.

This host does not provision a network namespace/firewall or OS memory sandbox.
Browser routing/CSP/process separation are application protections, not a claim
of OS network isolation. Real browser vulnerabilities remain outside this audit
engine's modeled threat coverage. External-JavaScript-dependent content and live
server behavior are explicitly unobserved; screenshot/mobile appearance can
differ where stylesheets were external. Missing offline content is not a site
defect. Automated keyboard/form/mobile observations are partial checks, not
accessibility certification.

## Verification

`tests/test_network_security.py` uses fake sockets to verify dangerous IPv4/IPv6
destinations, mixed DNS answers, address pinning and SNI, redirect rejection,
slow-header deadlines, truncation, compressed responses and cancellation.
`tests/test_crawler.py` uses `tests/fixture_client.py`, an in-memory transport
with reserved `https://fixture.test` URLs. There is no production local bypass.
`tests/test_render_capture.py` uses real optional Chrome/Playwright over stored
fixtures to verify inline JS capture, CSP network rejection, screenshot/keyboard
and mobile extraction, URL-only refusal and worker cancellation.
