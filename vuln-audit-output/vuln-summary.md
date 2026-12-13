# Vulnerability Audit Summary

**Generated:** 2026-12-13T14:15:26.759586+00:00

## Summary

- **Total Vulnerabilities:** 14
- **Critical:** 0
- **High:** 0
- **Medium:** 0
- **Low:** 14
- **Production Dependencies:** 14
- **Development Dependencies:** 0

## Low Severity

### chromadb 1.5.1 (prod)

- **CVE:** PYSEC-2026-311
- **Aliases:** GHSA-f4j7-r4q5-qw2c, CVE-2026-45829
- **Description:** A pre-authentication, code injection vulnerability in version 1.0.0 or later of the ChromaDB Python project allows an unauthenticated attacker to run arbitrary code on the server by sending a malicious model repository and trust_remote_code set to true in the /api/v2/tenants/{tenant}/databases/{db}/collections endpoint.
- **Fixed in:** No fix version available

### chromadb 1.5.1 (prod)

- **CVE:** PYSEC-2026-3814
- **Aliases:** CVE-2026-45833, GHSA-36p7-vc44-83pf
- **Description:** A code injection vulnerability in version 0.4.17 or later of the ChromaDB Python project allows an authenticated attacker to run arbitrary code on the server by sending a malicious model repository and trust_remote_code set to true in the /api/v2/tenants/default_tenant/databases/default_database/collections/{collection_id} if they have the UPDATE_COLLECTION permission.
- **Fixed in:** No fix version available

### chromadb 1.5.1 (prod)

- **CVE:** PYSEC-2026-3815
- **Aliases:** CVE-2026-45831, GHSA-xph7-9rjv-w5fr
- **Description:** The SimpleRBACAuthorizationProvider authorization provider in versions 0.5.0 or later of the ChromaDB Python project evaluates whether a user holds a given permission but never checks which tenant, database, or collection that permission applies to allowing users to perform cross tenant actions.
- **Fixed in:** No fix version available

### chromadb 1.5.1 (prod)

- **CVE:** PYSEC-2026-3813
- **Aliases:** GHSA-2wm9-hf6c-p5cr, CVE-2026-45830
- **Description:** A lack of authorization validation in version 0.4.17 or later of the ChromaDB Python project allows any authenticated users to arbitrarily read, write, update, or delete data in any tenant's collection regardless of which tenant they belong to.
- **Fixed in:** No fix version available

### ecdsa 0.19.2 (prod)

- **CVE:** PYSEC-2026-1325
- **Aliases:** GHSA-wj6h-64fc-37mp, CVE-2024-23342
- **Description:** python-ecdsa has been found to be subject to a Minerva timing attack on the P-256 curve. Using the `ecdsa.SigningKey.sign_digest()` API function and timing signatures an attacker can leak the internal nonce which may allow for private key discovery. Both ECDSA signatures, key generation, and ECDH operations are affected. ECDSA signature verification is unaffected. The python-ecdsa project considers side channel attacks out of scope for the project and there is no planned fix.
- **Fixed in:** No fix version available

### orjson 3.11.6 (prod)

- **CVE:** PYSEC-2026-4405
- **Aliases:** GHSA-xx49-6mph-j9xm, CVE-2026-111189
- **Description:** `orjson.loads()` reads the buffer address and length of a C-contiguous `memoryview` without checking whether the view has been released. If an application passes a released view after its backing storage has been freed, the decoder reads from freed memory. This can crash the process or expose data from another request if the allocator has reused the memory for that request. 
- **Fixed in:** No fix version available

### orjson 3.11.6 (prod)

- **CVE:** PYSEC-2026-4403
- **Aliases:** CVE-2026-111182, GHSA-8w9h-qcf8-jg86
- **Description:** `orjson.loads()` caches JSON object keys by a 64-bit hash. When two keys have the same hash, the decoder reuses the cached key without comparing the strings.  An attacker can supply a colliding key to make the decoder assign a value to the wrong field in the same document or in a later request handled by the same process. This can hide or overwrite a field used for authorization and bypass access controls, even if the application verifies a signature over the original JSON bytes. 
- **Fixed in:** No fix version available

### orjson 3.11.6 (prod)

- **CVE:** PYSEC-2026-4406
- **Aliases:** CVE-2026-120506, GHSA-x24x-6cph-g679
- **Description:** When `orjson.dumps()` serializes nested arrays in its default compact format, the array contents can exhaust the space reserved for the closing brackets. In release builds, the serializer can then write `]` past the end of the output buffer and corrupt the heap.  Versions 3.10.6 through 3.13.0 are affected on all platforms. In the 3.8.x series, only the following PyPI wheels are affected.  - macOS and glibc-based Linux (manylinux), 3.8.4 through 3.8.9 - musl-based Linux (musllinux), 3.8.4 throug...
- **Fixed in:** No fix version available

### python-jose 3.5.0 (prod)

- **CVE:** PYSEC-2026-4298
- **Aliases:** GHSA-3qf3-8w2g-rqmx, CVE-2026-85394
- **Description:** python-jose through 3.5.0 fails to properly validate asymmetric keys in HMAC initialization, accepting DER-encoded public keys that lack PEM armor or SSH prefixes. Attackers holding the service's public key can forge HS256 tokens that pass verification when algorithms are not explicitly restricted. This is an incomplete fix for CVE-2024-33663.
- **Fixed in:** No fix version available

### starlette 0.52.1 (prod)

- **CVE:** PYSEC-2026-161
- **Aliases:** CVE-2026-48710, X41-2026-002, GHSA-86qp-5c8j-p5mr
- **Description:** Starlette reconstructs the requested URL based on the HTTP Host request header and requested path, but does not perform any validation of the Host header value. This allows attackers to inject paths into the host part, prepending the actual path. However, routing in Starlette is based on the actual request path. This inconsistent interpretation of HTTP requests may lead to issues such as authentication bypass when the authentication depends on the reconstructed URL’s path.
- **Fixed in:** 1.0.1

### starlette 0.52.1 (prod)

- **CVE:** PYSEC-2026-249
- **Aliases:** CVE-2026-54283, GHSA-82w8-qh3p-5jfq
- **Description:** Starlette is a lightweight ASGI framework/toolkit. From 0.4.1 until 1.3.1, request.form() accepts max_fields and max_part_size to bound resource consumption while parsing form data. These limits are enforced for multipart/form-data, but silently ignored for application/x-www-form-urlencoded. An unauthenticated attacker can therefore send a urlencoded body with an arbitrarily large number of fields or an arbitrarily large field, even when the application configured limits it believed would apply....
- **Fixed in:** 1.3.1

### starlette 0.52.1 (prod)

- **CVE:** PYSEC-2026-248
- **Aliases:** GHSA-jp82-jpqv-5vv3, CVE-2026-54282
- **Description:** Starlette is a lightweight ASGI framework/toolkit. Prior to 1.3.0, the HTTP request path is not validated before being used to reconstruct request.url. Because request.url is rebuilt by concatenating {scheme}://{host}{path} and re-parsing the result, a path that does not begin with / (for example @google.com) moves the authority boundary during re-parsing, so request.url.hostname and request.url.netloc become attacker-controlled. Code that reads request.url.hostname (rather than the Host header ...
- **Fixed in:** 1.3.0

### starlette 0.52.1 (prod)

- **CVE:** PYSEC-2026-2281
- **Aliases:** CVE-2026-48818, GHSA-wqp7-x3pw-xc5r
- **Description:** Starlette is a lightweight ASGI framework/toolkit. In versions 1.0.1 and earlier, StaticFiles on Windows is vulnerable to SSRF. An UNC path such as \\attacker.com\share can cause os.path.realpath to initiate an outbound SMB connection before the path is rejected, exposing the service account’s NTLMv2 credentials for offline cracking or relay even though the HTTP response is only a 404. The issue affects default follow_symlink=False deployments, including frameworks built on Starlette such as Fas...
- **Fixed in:** 1.1.0

### starlette 0.52.1 (prod)

- **CVE:** PYSEC-2026-2280
- **Aliases:** GHSA-x746-7m8f-x49c, CVE-2026-48817
- **Description:** Starlette is a lightweight ASGI framework/toolkit. In versions 1.0.1 and below, when dispatching a request, HTTPEndpoint selects the handler by lowercasing the HTTP method and looking it up as an attribute with getattr, without restricting the lookup to a known set of HTTP verbs. When an HTTPEndpoint subclass is registered through Route(...) without an explicit methods= argument, the route does not constrain the method and every method reaches the endpoint. If a non-standard HTTP method whose lo...
- **Fixed in:** 1.1.0
