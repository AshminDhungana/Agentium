# Vulnerability Audit Summary

**Generated:** 2026-12-12T05:25:41.173163+00:00

## Summary

- **Total Vulnerabilities:** 199
- **Critical:** 2
- **High:** 32
- **Medium:** 22
- **Low:** 143
- **Production Dependencies:** 198
- **Development Dependencies:** 1

## Critical Severity

### pillow 12.2.0 (prod)

- **CVE:** GHSA-w889-685w-c8fh
- **Aliases:** CVE-2026-112900
- **Description:** ### Summary `PIL.EpsImagePlugin.Ghostscript()` builds the Ghostscript command line using the input file path (`fp.name`) **without sanitization**, placing it at `-f <infile>`. A filename beginning with `-` is interpreted by Ghostscript as an option, giving command-line argument injection; chainable to RCE (see Impact). Reproduces with Pillow's default invocation (with `-dSAFER` enabled).  ### Details _Give all details on the vulnerability. Pointing to the incriminated source code is very helpful...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-332p-7hrc-92wf
- **Aliases:** CVE-2026-112393
- **Description:** ``` ============================================================================ Heap buffer overflow in _tiffWriteProc when saving TIFF to BytesIO Location: src/libImaging/TiffDecode.c:94  in _tiffWriteProc() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  Pillow can write attacker-chosen data past the end of a heap buffer when it saves a TIFF image to an in-memory destination such as `io.BytesIO` rather than t...
- **Fixed in:** 13.0.0

## High Severity

### black 24.10.0 (prod)

- **CVE:** GHSA-cg8m-r9f2-5wm2
- **Aliases:** CVE-2026-114134
- **Description:** ### Summary  The GitHub Action bundled with Black can read the version from `tool.black.required-version` if `use_pyproject` is set to True. This version is not validated and therefore can be used to execute untrusted code in the context of a victim's repository.  ### Details  This is similar to the previous CVE-2026-31900. The value in `tool.black.required-version` is accepted as the version to be installed by the action without validation.  ### Proof of concept  Reproduction requires a victim ...
- **Fixed in:** 26.10.1

### cryptography 45.0.7 (prod)

- **CVE:** GHSA-537c-gmf6-5ccf
- **Description:** pyca/cryptography's wheels include a statically linked copy of OpenSSL. The versions of OpenSSL included in wheels prior to cryptograph 48.01 are vulnerable to a security issue. More details about the vulnerability itself can be found in https://openssl-library.org/news/secadv/20260609.txt.  If you are building cryptography source ("sdist") then you are responsible for upgrading your copy of OpenSSL. Only users installing from wheels built by the cryptography project (i.e., those distributed on ...
- **Fixed in:** 48.0.1

### gitpython 3.1.50 (prod)

- **CVE:** GHSA-83vg-56qc-22m7
- **Aliases:** CVE-2026-114145
- **Description:** ### Summary   `create_submodule(name, path, url)` clones a submodule into the repo's own `.git` directory before it rejects the path. A `path` of ".git/hooks" is accepted by the pre-clone check, so the submodule is cloned straight into the live hooks directory, and a file named `post-checkout` in the submodule becomes an executable `.git/hooks/post-checkout`. On 3.2.0+ the later index check does raise `ValueError`, but only after the clone already wrote to disk, and it does not remove the plante...
- **Fixed in:** 3.2.1

### gitpython 3.1.50 (prod)

- **CVE:** GHSA-23mf-xhv8-69c2
- **Aliases:** CVE-2026-110859
- **Description:** > **A note on the referenced files.** This report was submitted through GitHub's private > vulnerability reporting API, which carries no attachments. Every transcript this report leans > on is reproduced **inline above**, verbatim. The file names it mentions (`poc.sh`, `poc.log`, > per-case transcripts, `evidence.md`, `negative-controls.md`, blob-sweep tables) are the local > evidence bundle those inline excerpts were extracted from, with a checksum manifest. I am happy > to send the bundle by a...
- **Fixed in:** 3.2.0

### gitpython 3.1.50 (prod)

- **CVE:** GHSA-f9j4-qggq-h239
- **Aliases:** CVE-2026-110858
- **Description:** ## Summary  `Remote.pull()` in GitPython forwards its positional `refspec` argument directly to the `git pull` child process while its unsafe-option guard inspects only keyword arguments. An application that passes attacker-influenced data as the `refspec` (for example a user-supplied branch or refspec parameter in a web or CI service) can supply an option-shaped value such as `--upload-pack=<command>`. The value bypasses the `unsafe_git_pull_options` check, is placed after the `--` separator on...
- **Fixed in:** 3.2.0

### gitpython 3.1.50 (prod)

- **CVE:** GHSA-m64x-33q8-m5h7
- **Aliases:** CVE-2026-110856
- **Description:** ### Summary  This is a residual of GHSA-g5vv-9gxw-82hx / CVE-2026-87819. The 3.1.60 fix made `Actor._from_string` regex-free, but `parse_actor_and_date` still runs `_re_actor_epoch` on the same author/committer/tagger line one step earlier. That pattern backtracks quadratically when the trailing epoch or timezone is missing or malformed, so the same class of slow parse is still reachable in 3.1.62.  ### Details  `git/objects/util.py:322`:  ```python _re_actor_epoch = re.compile(r"^.+? (.*) (\d+)...
- **Fixed in:** 3.2.0

### gitpython 3.1.50 (prod)

- **CVE:** GHSA-w8jc-g24h-crhw
- **Aliases:** CVE-2026-110857
- **Description:** ### Summary  GitPython has spent 2022-2026 rolling out two reusable guards method-by-method: `Git.check_unsafe_protocols(url)` (raises `UnsafeProtocolError` for `<transport>::` remote-helper URLs - CVE-2022-24439) and `Git.check_unsafe_options(...)` (raises `UnsafeOptionError` for denylisted option spellings - CVE-2023-40267, CVE-2026-42215, CVE-2026-67323). Three wrapper methods that build a `git` argv from caller-controlled values still have **neither**:  1. **`Git.ls_remote`** (git/cmd.py:112...
- **Fixed in:** 3.2.0

### mcp 1.28.1 (prod)

- **CVE:** GHSA-qx49-fqc8-xw99
- **Aliases:** CVE-2026-115563
- **Description:** ### Summary In affected versions, the SDK's OAuth client support (`mcp.client.auth`) let the MCP server a client connected to decide where the client's OAuth credentials were sent:  - the authorization server metadata `issuer` was not validated on every discovery path, and - stored or pre-provisioned client credentials were not bound to the authorization server they belong to.  A malicious or compromised MCP server could therefore direct them to a token endpoint of its choosing:  - by naming its...
- **Fixed in:** 1.30.0, 2.2.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-p4wg-p73j-c528
- **Aliases:** CVE-2026-112895
- **Description:** ### Summary When an application appends to an existing PDF with `Image.save(..., format="PDF", append=True)`, Pillow parses that file with `PdfParser`. Two recursive parsers have no effective bound. `linearize_page_tree` follows `/Kids` with no visited set or depth limit, so a cyclic or duplicated page tree recurses without end. `read_prev_trailer` rejects only an exactly repeated `/Prev` offset, so a long chain of unique offsets still recurses. The trailer-loop guard added for CVE-2026-42310 do...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-65qm-jvmh-6pqg
- **Aliases:** CVE-2026-112400
- **Description:** ``` ============================================================================ GIF seek keeps rejected size after DecompressionBombError, allowing DoS Location: src/PIL/GifImagePlugin.py:293  in GifImageFile._seek() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  A GIF of about 60 bytes can make Pillow allocate gigabytes of memory. This affects applications that catch the "image too large" error raised while s...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-q45j-58j2-45rg
- **Aliases:** CVE-2026-112897
- **Description:** ``` ============================================================================ TiffDecode returns uninitialized memory as pixels for short JPEG strips Location: src/libImaging/TiffDecode.c:554  in _decodeStrip() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  Pillow hands back leftover process memory as image pixels when it opens a small crafted TIFF file. Anyone who can get an application to open their image,...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-c6hw-5grf-ff96
- **Aliases:** CVE-2026-112404
- **Description:** ``` ============================================================================ OOB read in TiffDecode.c tile and RGBA paths leaks heap memory into pixels Location: src/libImaging/TiffDecode.c:483  in _decodeTile() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  Pillow reads past the end of a heap buffer when decoding certain malformed compressed TIFF files, and copies the bytes it reads into the pixels of the ...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-j4m9-6w36-pw47
- **Aliases:** CVE-2026-112893
- **Description:** ### Summary When text is drawn with a non-zero stroke width, Pillow creates a FreeType stroker and then loads each glyph. If `FT_Load_Glyph` fails for a glyph, the cleanup path calls `FT_Done_Glyph` on the `glyph` variable. That variable is not initialized before the first measurement loop, and in the render loop it is not reset to NULL after each glyph is freed. A malformed font loaded from untrusted bytes can force the load error and reach this free. This is a latent memory-safety defect; whet...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-22hg-r758-rrw9
- **Aliases:** CVE-2026-112390
- **Description:** ``` ============================================================================ Infinite loop in MIC n_frames when the embedded TIFF has 3+ IFDs Location: src/PIL/MicImagePlugin.py:86  in MicImageFile.tell() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  A crafted 5.6 KB image file makes Pillow loop forever at 100% CPU when an application asks how many frames the image has. This only affects installations that...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-jg86-v3jv-hrpm
- **Aliases:** CVE-2026-112894
- **Description:** ``` ============================================================================ Quadratic-time DoS in PDF save_all (PdfParser.next_object_id) Location: src/PIL/PdfParser.py:629  in next_object_id() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  Pillow's PDF writer takes time proportional to the square of the number of frames when it saves a multi-frame image as a multi-page PDF. Anyone who can get an applicati...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-f2g6-542v-9j58
- **Aliases:** CVE-2026-112406
- **Description:** ``` ============================================================================ Infinite loop in PdfParser.rewrite_pages on page tree Parent cycle Location: src/PIL/PdfParser.py:505  in PdfParser.rewrite_pages() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  A PDF file of a few hundred bytes makes Pillow hang forever, holding one processor core at 100%, when an application tries to append an image to it. Anyon...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-5xm2-6676-qcp9
- **Aliases:** CVE-2026-112399
- **Description:** ``` ============================================================================ APNG background disposal allocates full canvas before decompression bomb check Location: src/PIL/PngImagePlugin.py:1000  in PngImageFile._seek() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  A 126-byte animated PNG file makes Pillow's `Image.open()` allocate and fill memory sized by the image dimensions the file claims, before Pil...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-gg2r-wvfm-q9rx
- **Aliases:** CVE-2026-112892
- **Description:** ### Summary The MSP RLE decoder expands run-length data into an in-memory buffer with no cap tied to the declared image size. A small file that passes the pixel-count check can force hundreds of megabytes or more of allocation when the application loads pixels.  ### Details The MSP decoder writes each run into an unbounded `io.BytesIO` and can expand roughly 85x per run:  - `src/PIL/MspImagePlugin.py:144-146`  ### Impact Memory-exhaustion denial of service from a tiny crafted image in any applic...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-mrfp-p49p-3hf2
- **Aliases:** CVE-2026-96640
- **Description:** ### Summary Pillow's documented PDF append path can spend disproportionate CPU time on a compact malformed PDF page tree.  An attacker who can supply an existing PDF to an application that appends an image with `Image.save(..., format="PDF", append=True)` can provide a malformed `/Pages` tree where each level repeats the same child `/Pages` reference in `/Kids`. Pillow treats the graph as a tree and expands each repeated reference in `PdfParser.linearize_page_tree()` without tracking visited or ...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-g7cr-3p24-7wf7
- **Aliases:** CVE-2026-96778
- **Description:** ``` ============================================================================ Heap buffer overflow writing JPEG comment after ICC profile fills buffer Location: src/libImaging/JpegEncode.c:330  in ImagingJpegEncode() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  A heap buffer overflow in Pillow's JPEG encoder lets anyone who can supply an image write up to 64 KB of bytes they choose, followed by the rest of...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-78g4-xqwv-q3g8
- **Description:** ### Summary  Every Pillow wheel from 11.1.0 onward bundles a libopenjp2 containing a heap-buffer-overflow **write** that is fixed upstream on master but has never appeared in an OpenJPEG release. See https://osv.dev/vulnerability/OSV-2025-219  Because the wheel bundles its own copy, a patched host OS does not help. It is reachable from `Image.open(fp); im.load()` with default settings.  I am reporting it here rather than only upstream because Pillow is where the vulnerable binary actually reache...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-xcvg-w56q-r89m
- **Aliases:** CVE-2026-128067
- **Description:** ``` ============================================================================ ANT-2026-CS7N494P  [high]  CWE-787  memory-safety Heap buffer overflow saving TIFF with libtiff when tags override image size Location: src/libImaging/TiffDecode.c:1035  in ImagingLibTiffEncode() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  When Pillow saves an image as a compressed TIFF, size information taken from the image's m...
- **Fixed in:** 13.0.0

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-6c7f-9265-g8fw
- **Aliases:** CVE-2026-115572
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires loading relevant parts of a file (like their pages) where the same, but non-existent indirect object is referenced multiple times.  ### Patches  This has been fixed in [pypdf==6.21.2](https://github.com/py-pdf/pypdf/releases/tag/6.21.2).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4240](https://github.com/py-pdf/pypdf/pull/4240).
- **Fixed in:** 6.21.2

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-jr96-gvgh-j3r4
- **Aliases:** CVE-2026-115585
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires cross-reference streams with repeated malformed cross-reference streams.  ### Patches  This has been fixed in [pypdf==6.21.2](https://github.com/py-pdf/pypdf/releases/tag/6.21.2).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4240](https://github.com/py-pdf/pypdf/pull/4240).  ### Notes  This is a follow-up to https://github.com/py-pdf/pypdf/securi...
- **Fixed in:** 6.21.2

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-gmh7-3g9r-mjh5
- **Aliases:** CVE-2026-115580
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires opening a file with large/wrong upper limits in the xref table.  ### Patches  This has been fixed in [pypdf==6.21.2](https://github.com/py-pdf/pypdf/releases/tag/6.21.2).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4239](https://github.com/py-pdf/pypdf/pull/4239).
- **Fixed in:** 6.21.2

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-62m5-6wh8-28x7
- **Aliases:** CVE-2026-119208
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large runtimes/memory usage. This requires accessing the page count of an encrypted PDF file, which itself declares a wrong `/Count` value.  ### Patches  This has been fixed in [pypdf==6.21.3](https://github.com/py-pdf/pypdf/releases/tag/6.21.3).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4270](https://github.com/py-pdf/pypdf/pull/4270).
- **Fixed in:** 6.21.3

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-42gh-23hr-vphw
- **Aliases:** CVE-2026-119206
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large runtimes. This requires retrieving the page labels of a file.  ### Patches  This has been fixed in [pypdf==6.21.3](https://github.com/py-pdf/pypdf/releases/tag/6.21.3).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4251](https://github.com/py-pdf/pypdf/pull/4251).
- **Fixed in:** 6.21.3

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-x3rh-gjgm-fmqc
- **Aliases:** CVE-2026-119209
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory usage. This requires opening a file with cross-reference streams.  ### Patches  This has been fixed in [pypdf==6.21.3](https://github.com/py-pdf/pypdf/releases/tag/6.21.3).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4269](https://github.com/py-pdf/pypdf/pull/4269).
- **Fixed in:** 6.21.3

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-4vqv-7265-gm2w
- **Aliases:** CVE-2026-119207
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory usage. This requires loading an invalid dictionary.  ### Patches  This has been fixed in [pypdf==6.21.3](https://github.com/py-pdf/pypdf/releases/tag/6.21.3).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4265](https://github.com/py-pdf/pypdf/pull/4265).
- **Fixed in:** 6.21.3

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-5849-834g-hvw5
- **Aliases:** CVE-2026-119203
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to an infinite loop. This requires opening an incomplete file without a `trailer`.  ### Patches  This has been fixed in [pypdf==6.21.4](https://github.com/py-pdf/pypdf/releases/tag/6.21.4).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4289](https://github.com/py-pdf/pypdf/pull/4289).
- **Fixed in:** 6.21.4

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-mfr5-77xh-9j7h
- **Aliases:** CVE-2026-119205
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to an infinite loop. This requires cloning/duplicating a `DictionaryObject`.  ### Patches  This has been fixed in [pypdf==6.21.4](https://github.com/py-pdf/pypdf/releases/tag/6.21.4).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4288](https://github.com/py-pdf/pypdf/pull/4288).
- **Fixed in:** 6.21.4

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-cggf-277g-3q54
- **Aliases:** CVE-2026-119204
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory usage. This requires parsing the page tree with many shared resources.  ### Patches  This has been fixed in [pypdf==6.21.4](https://github.com/py-pdf/pypdf/releases/tag/6.21.4).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4290](https://github.com/py-pdf/pypdf/pull/4290).
- **Fixed in:** 6.21.4

## Medium Severity

### gitpython 3.1.50 (prod)

- **CVE:** GHSA-fx3j-rwgx-fr94
- **Aliases:** CVE-2026-110855
- **Description:** ### Summary `Repo._clone()`'s handling of `separate_git_dir` never disables `Git.polish_url()`'s environment-variable expansion, unlike every other caller of that helper that handles attacker-influenced data. Since `separate_git_dir` can be derived from an attacker-controlled `.gitmodules` submodule name, a completely ordinary `clone` + `submodule_update(init=True, recursive=True)` on a malicious repository expands an environment variable of the attacker's choosing and exposes its value both as ...
- **Fixed in:** 3.2.0

### mcp 1.28.1 (prod)

- **CVE:** GHSA-84m7-p3x7-pcfv
- **Aliases:** CVE-2026-59951
- **Description:** ### Summary In affected versions, a Streamable HTTP server in stateful mode (the default) never reclaimed session state:  - sessions did not expire; - a client `DELETE` ended the session but left its entry registered; - a session whose first request was refused stayed registered with a running task.  Each session also kept its parsed `initialize` parameters, and the number of sessions was unlimited. A client that could reach the endpoint could grow server memory without bound using ordinary shor...
- **Fixed in:** 1.30.0, 2.2.0

### mcp 1.28.1 (prod)

- **CVE:** GHSA-5h93-6whr-6q8j
- **Aliases:** CVE-2026-116685
- **Description:** ### Summary In affected versions, the SDK's Streamable HTTP and SSE client transports followed HTTP redirects to any host. If the configured MCP endpoint answered with a redirect to a different origin:  - custom headers set on the client (for example an `X-API-Key` credential) were sent to that origin, and - on a `307` or `308` redirect the request body was re-sent there too.  The SDK's OAuth client providers followed redirects on their own discovery, registration and token requests in the same ...
- **Fixed in:** 1.30.0, 2.2.0

### mcp 1.28.1 (prod)

- **CVE:** GHSA-w4fh-qvv9-3v23
- **Aliases:** CVE-2026-116684
- **Description:** ### Summary In affected versions, the SDK's server-side bearer authentication had no way to check that a token was issued for your server (its audience). Where one authorization server issues tokens for several services, a valid token for another service was also accepted by your MCP server.  ### Am I affected? Yes, if your HTTP server uses the SDK's bearer authentication (`auth=AuthSettings(...)` with `token_verifier=`), its authorization server also issues tokens for other services, and your `...
- **Fixed in:** 1.30.0, 2.2.0

### mcp 1.28.1 (prod)

- **CVE:** GHSA-rwrf-2pqf-9j8j
- **Aliases:** CVE-2026-116686
- **Description:** ### Summary In affected versions, when a connected MCP server declared an `outputSchema` for a tool, the SDK's client validated each `call_tool` result with `jsonschema`'s default resolver, which fetches any `$ref` it cannot resolve locally by opening the URL. A server could therefore put an `http://`, `https://` or `file://` reference in a tool's output schema and make the client:  - request that URL, or read that local file, from the client's own network position on every call of the tool (the...
- **Fixed in:** 1.30.0, 2.2.0

### opentelemetry-api 1.29.0 (prod)

- **CVE:** GHSA-xcq7-p3pf-p88h
- **Aliases:** CVE-2026-114603
- **Description:** ## Summary `TraceState.from_header` splits the inbound W3C `tracestate` header with a regular expression that starts with an unbounded optional-whitespace run, and no length limit is applied first. A run of spaces or tabs that is not followed by a comma costs O(N²) CPU. A single unauthenticated request with a ~100 KB `tracestate` keeps the handling worker busy for ~6 s (spaces) to ~12 s (tabs); under an asyncio server it blocks every other connection for that time.  ## Affected component / versi...
- **Fixed in:** 1.45.1

### opentelemetry-api 1.29.0 (prod)

- **CVE:** GHSA-mf5v-w3w3-f6cg
- **Aliases:** CVE-2026-126360
- **Description:** ## Summary  `TraceContextTextMapPropagator.extract()` in `opentelemetry-api` is vulnerable to regular expression denial of service (ReDoS) when processing a specially crafted `traceparent` value.  A malformed value containing a trace-context prefix followed by a long whitespace sequence and an embedded newline triggers quadratic-time regex backtracking. Applications that extract trace context from untrusted carriers accepting such strings can experience excessive CPU consumption and request-proc...
- **Fixed in:** 1.45.2

### pillow 12.2.0 (prod)

- **CVE:** GHSA-462x-pgg6-55fp
- **Aliases:** CVE-2026-112395
- **Description:** ### Summary  Pillow's libImaging `_decodeTile` decoder, used to decode tiled TIFF images, allocates a per-tile buffer using `realloc(state->buffer, TIFFTileSize(tiff))`. After each `TIFFReadTile` it then iterates `tile_y` from 0 up to `current_tile_length` and calls the configured row unpacker (here `copy4`) with the source pointer `state->buffer + tile_y * row_byte_size`. When libtiff returns a `tile_bytes_size` smaller than the worst-case `row_byte_size * tile_length`, the inner stride-and-cop...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-vx6w-vv9f-6gvg
- **Aliases:** CVE-2026-112899
- **Description:** ``` ============================================================================ EPS load(scale) lets Ghostscript render past the decompression bomb limit Location: src/PIL/EpsImagePlugin.py:92  in Ghostscript() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  When an application opens an untrusted Encapsulated PostScript file and asks Pillow to render it at a larger scale, Pillow has Ghostscript produce an image...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-fc9g-5qg7-mf45
- **Aliases:** CVE-2026-112891
- **Description:** On Pillow 12.3.0 and upstream `main` (`ad277e2761b489681e71b51e91367d46b0ceabb9`), a GIF with a long comment makes `_get_global_header()` copy portions of the comment repeatedly when saving, including comments carried over from untrusted images. I suggest provisional **Moderate** severity for crafted-image CPU denial of service, with CVSS-B 6.9 assuming a network service automatically opens unauthenticated uploads and they are resaved as GIFs; impact depends on input-size, concurrency, and worke...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-74r2-7ff9-mjj2
- **Aliases:** CVE-2026-112401
- **Description:** ``` ============================================================================ Quadratic GIF comment concatenation allows DoS in Image.open() Location: src/PIL/GifImagePlugin.py:266  in GifImageFile._seek() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  Opening a crafted GIF file with `Image.open()` takes time that grows with the square of the file's size, so anyone who can submit an image to a service that u...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-254f-3936-288h
- **Aliases:** CVE-2026-112391
- **Description:** ### Summary `PdfParser`'s `get_value()` can recurse without any limit and crash with an uncaught `RecursionError`. It is reachable through `Image.save(im, fp=<pdf>, format="PDF", append=True)` when the existing PDF file is attacker-controlled. This is the same class of bug as https://github.com/advisories/GHSA-r73j-pqj5-w3x7 (the /Prev trailer chain loop, fixed earlier this year), in the same file, but in two different functions that fix did not touch.  ### Details **`get_value()` in `src/PIL/Pd...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-24rc-8hj2-v98c
- **Aliases:** CVE-2026-96638
- **Description:** ## Summary BmpRleDecoder can be forced to allocate gigabytes of memory from a kilobyte-sized crafted BMP file via unbounded growth in the delta escape and absolute mode branches.  ## Affected versions All versions up to and including current HEAD (v13.0.0.dev0, commit e7a7ea84)  ## Root cause BmpRleDecoder.decode() (BmpImagePlugin.py:327-395) builds a Python bytearray `data` with dest_length = xsize*ysize, looping `while len(data) < dest_length`. The loop condition is only checked at the TOP; in...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** GHSA-wqgw-9xfh-qf2g
- **Aliases:** CVE-2026-128066
- **Description:** ``` ============================================================================ ANT-2026-D7STJUWL  [medium]  CWE-770  dos Memory DoS in TIFF and EXIF IFD parsing via overlapping tag data Location: src/PIL/TiffImagePlugin.py:927  in ImageFileDirectory_v2.load() Commit:   a707c6b21c313880d0771e54965d142dd42358b6 ============================================================================ ```  A small, crafted image file can make Pillow use thousands of times its own size in memory while the file ...
- **Fixed in:** 13.0.0

### pylint 4.0.5 (prod)

- **CVE:** GHSA-22qq-2fwx-7p67
- **Aliases:** CVE-2026-114608
- **Description:** ### Impact  Since 2006 / pylint 0.15.2, pylint caches its stats as pickles in `PYLINT_HOME` and reload them on the next run with `pickle.load`. Someone without access to the configuration or linted code, but with access to the cache directory (predictable `PYLINT_HOME` on a multi-user host) can write a crafted pickle that will runs arbitrary code when pylint access its stat cache.  ### Patches  From pylint 4.0.9, the result cache is now stored as JSON instead of pickle, preventing code-execution...
- **Fixed in:** 4.0.9

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-qfv9-64jg-mh7p
- **Aliases:** CVE-2026-113792
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to an infinite loop. This requires calling `find_outline_item` on a `PdfWriter`.  ### Patches  This has been fixed in [pypdf==6.20.1](https://github.com/py-pdf/pypdf/releases/tag/6.20.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4188](https://github.com/py-pdf/pypdf/pull/4188).
- **Fixed in:** 6.20.1

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-7mh2-4gg2-979f
- **Aliases:** CVE-2026-113795
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory consumption. This requires accessing any stream with a large amount of filters or multiple filters which pass around large amounts of data.  ### Patches  This has been fixed in [pypdf==6.20.0](https://github.com/py-pdf/pypdf/releases/tag/6.20.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4173](https://github.com/py-pdf/pypdf/pull/4173).
- **Fixed in:** 6.20.0

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-9mx8-4j7g-633p
- **Aliases:** CVE-2026-113793
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to an infinite loop. This requires removing an object from a tree, for example an outline item.  ### Patches  This has been fixed in [pypdf==6.20.1](https://github.com/py-pdf/pypdf/releases/tag/6.20.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4188](https://github.com/py-pdf/pypdf/pull/4188).
- **Fixed in:** 6.20.1

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-39mj-jf6j-2qj3
- **Aliases:** CVE-2026-113794
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to an infinite loop. This requires an incomplete file which ends inside the xref table.  ### Patches  This has been fixed in [pypdf==6.20.0](https://github.com/py-pdf/pypdf/releases/tag/6.20.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4170](https://github.com/py-pdf/pypdf/pull/4170).  ### Notes  This has been reported through both the secure channel and as a public issue a...
- **Fixed in:** 6.20.0

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-cgf9-327m-v77c
- **Aliases:** CVE-2026-113791
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory usage. This requires parsing content streams with many small operations.  ### Patches  This has been fixed in [pypdf==6.21.0](https://github.com/py-pdf/pypdf/releases/tag/6.21.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4218](https://github.com/py-pdf/pypdf/pull/4218).
- **Fixed in:** 6.21.0

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-f54x-cmq8-qg57
- **Aliases:** CVE-2026-113790
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory usage. This requires parsing arrays and/or dictionaries with lots of elements.  ### Patches  This has been fixed in [pypdf==6.21.0](https://github.com/py-pdf/pypdf/releases/tag/6.21.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4218](https://github.com/py-pdf/pypdf/pull/4218).
- **Fixed in:** 6.21.0

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-6vvc-x485-93v7
- **Aliases:** CVE-2026-113789
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory usage and/or long runtimes. This requires retrieving the form fields of a document.  ### Patches  This has been fixed in [pypdf==6.21.0](https://github.com/py-pdf/pypdf/releases/tag/6.21.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4219](https://github.com/py-pdf/pypdf/pull/4219).
- **Fixed in:** 6.21.0

## Low Severity

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-3545
- **Aliases:** CVE-2026-69244, GHSA-cq5v-8q36-5273
- **Description:** ### Summary  An out-of-bounds heap read could occur in the C response parser while building an error message for a malformed response.  ### Impact  An attacker controlled server, or possibly an accidental response could trigger a DoS in the client.  ### Workaround  If unable to upgrade, the Python parser is unaffected and can be used with `AIOHTTP_NO_EXTENSIONS=1`.  ---  Patch: https://github.com/aio-libs/aiohttp/commit/49f65d54150397892f7bcc4aae887767d51c322d
- **Fixed in:** 3.14.3

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-3546
- **Aliases:** CVE-2026-69243, GHSA-mfx4-hv73-q22v
- **Description:** ### Summary  The HTTP parsers were vulnerable to a request smuggling attack relating to WebSocket upgrades.  ### Impact  If using the server-side component, it may be possible for an attacker to execute a request smuggling vulnerability using an edge case in the WebSocket upgrade procedure. AIOHTT is unaware of any public exploit code.  ---  Patch: https://github.com/aio-libs/aiohttp/commit/6ae358f0983c3f4d6f67692b2f8e65dc8e091c98
- **Fixed in:** 3.14.2

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-3547
- **Aliases:** CVE-2026-59881, GHSA-mq44-7p77-q5h7
- **Description:** ### Summary  The client accepts and decompresses frames with the RSV1 bit set even when the `permessage-deflate` extension was not negotiated.  ### Impact  A client may unexpectedly decompress WebSocket frames when explicitly opted out. This could lead to additional CPU/memory consumption, but is unlikely to be a significant issue unless a zip bomb vulnerability or similar is also present.  ---  Patch: https://github.com/aio-libs/aiohttp/commit/47fb6ae354d4fa22048f4dbe7dbf82b625f0a2f6
- **Fixed in:** 3.14.2

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4366
- **Aliases:** CVE-2026-111064, GHSA-5wr8-gcqf-gqf3
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, keepalive timeout handling is absent during the initial portion of a request. An attacker can keep an idle connection open indefinitely before sending any request data, consuming server connection capacity. This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4365
- **Aliases:** GHSA-494j-54xm-rwp3, CVE-2026-111063
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, the Secure attribute for a shared cookie is not enforced. An attacker can consequently cause a shared cookie marked Secure to be sent with an unencrypted request. This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4368
- **Aliases:** CVE-2026-111066, GHSA-9xw5-w5jj-pvcg
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. From 2.0.0 until 3.14.4, multipart request processing can retain an unbounded number of open file descriptors. An unauthenticated attacker can consequently exhaust file descriptors with specially crafted multipart requests when a handler uses Request.post(). This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4369
- **Aliases:** CVE-2026-111748, GHSA-f9xw-jh8m-3mwq
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, an attacker can send an absolute-form request that causes Request.scheme to use attacker-controlled request-target scheme data instead of the connection protocol. Applications that use Request.scheme for security decisions can consequently be tricked into treating an unencrypted connection as encrypted or an encrypted connection as unencrypted. This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4370
- **Aliases:** GHSA-gx76-c99x-2c96, CVE-2026-111749
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, Host-Only scope on an existing parent-domain cookie can be removed by a subdomain. A user who accesses an untrusted subdomain can consequently have host-only protections stripped from cookies, although impact is limited when applications do not reflect those cookies to a browser. This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4367
- **Aliases:** GHSA-6cjc-53gc-5rqm, CVE-2026-111065
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, Max-Age processing can overflow and skip closing a connection. An attacker can consequently exhaust the connection pool temporarily until garbage collection resolves the connections. This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4371
- **Aliases:** CVE-2026-111750, GHSA-pqxq-w44r-73xw
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, the pure Python parser accepts ambiguous HTTP request framing. An unauthenticated attacker can consequently smuggle requests when an application uses AIOHTTP_NO_EXTENSIONS or otherwise runs without a standard wheel and an intermediary interprets the framing differently. This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4389
- **Aliases:** CVE-2026-123817, GHSA-2g87-pp6c-29x5
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, the WebSocket reader retains one bytes object for each transport read while reassembling an incomplete frame. A malicious peer can split a frame into many tiny reads so per-object overhead substantially exceeds the payload bytes allowed by max_msg_size. The condition affects a server receiving frames from a malicious client and a client receiving frames from a malicious server, and can cause excessiv...
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4394
- **Aliases:** CVE-2026-128127, GHSA-24c4-3p7v-29cm
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, BodyPartReader.read_chunk() processing a multipart part with Content-Transfer-Encoding set to base64 keeps reading until the chunk length is a multiple of four without enforcing a byte limit. A short Content-Length or a long run of whitespace can cause one call to read the remaining body into memory before the size check or spin on the event loop. A remote attacker can send such a multipart request t...
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4393
- **Aliases:** CVE-2026-128126, GHSA-xgw8-8ccx-rmqh
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, Request.post() does not limit the number of fields in a URL-encoded form body, and inserting many repeated keys into MultiDict takes quadratic time on the event loop. A remote attacker can send a form POST within client_max_size to a handler that calls Request.post() and block the event loop. This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4391
- **Aliases:** GHSA-jm3w-gw2p-xjfj, CVE-2026-128124
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, Application.add_domain() converts every asterisk wildcard in a domain mask into a greedy regular-expression fragment, so a mask containing two or more wildcards can take polynomial time to reject a long Host header that does not match. A remote attacker can repeatedly send such headers to a server configured with a multi-wildcard domain mask and stall the event loop. This issue is fixed in version 3....
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4395
- **Aliases:** GHSA-3rp8-rxj8-mvjw, CVE-2026-128128
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, the C WebSocket reader adds a declared frame length to the size of an already buffered partial message using signed 64-bit arithmetic. A length near two to the power of 63 can overflow, allowing the max_msg_size check to pass. A remote peer can send a small non-final fragment followed by an oversized message and cause unbounded memory consumption. The Python WebSocket reader is unaffected. This issue...
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4392
- **Aliases:** CVE-2026-128125, GHSA-5pv8-vvhc-h7jv
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, Set-Cookie parsing treats unrecognized name=value attributes as additional cookies, while CookieJar does not limit the number of cookies stored or sent. A malicious server can make an aiohttp client accumulate a very large cookie set, consume memory and CPU repeatedly across redirects, and construct an excessively large Cookie header for later requests to the same domain. This issue is fixed in versi...
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4398
- **Aliases:** GHSA-28qf-cpwq-vmc2, CVE-2026-128130
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, when the pipelined request queue is full, the pure-Python parser stores the unparsed remainder internally and also returns the same data to its caller. After a handler declines an upgrade request, the caller feeds the remainder back to the parser, causing the buffer to grow with each handled request and dispatching already-handled requests to the application again. The issue affects deployments using...
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4400
- **Aliases:** GHSA-5rmc-48h2-hvcm, CVE-2026-128132
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, the WebSocket reader continues parsing frames already received after the receive queue pauses the transport, and empty messages are not counted toward the queue size. With permessage-deflate, one read of compressed frames can add many megabytes of decompressed messages to the receive queue. A remote peer can send many small or compressed messages faster than the application consumes them and cause ex...
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4397
- **Aliases:** CVE-2026-128129, GHSA-pw86-h8fm-j323
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, aiohttp buffers all additional connection data received while a request marked for upgrade, such as a WebSocket handshake, is being handled, without a size limit or flow control. A remote attacker can stream data behind an upgrade request to a handler that does not immediately accept or reject the upgrade and cause unbounded memory consumption. This issue is fixed in version 3.14.4.
- **Fixed in:** 3.14.4

### aiohttp 3.14.1 (prod)

- **CVE:** PYSEC-2026-4399
- **Aliases:** CVE-2026-128131, GHSA-h4cc-hm5h-fmm9
- **Description:** AIOHTTP is an asynchronous HTTP client/server framework for asyncio and Python. Prior to 3.14.4, aiohttp decompresses each member of a payload containing many concatenated gzip, deflate, or zstd streams by passing the entire remaining input to a new decompressor, causing quadratic CPU use. Empty members produce no output, so client_max_size and output backpressure do not limit the work. A remote attacker can block a server event loop with a crafted compressed request body or WebSocket message, a...
- **Fixed in:** 3.14.4

### aiosmtplib 3.0.2 (prod)

- **CVE:** PYSEC-2026-2338
- **Aliases:** CVE-2026-53533, GHSA-v3q9-hj7j-63hq
- **Description:** ### Summary  `aiosmtplib`'s `SMTP.mail()`, `SMTP.rcpt()`, `SMTP.vrfy()` and `SMTP.expn()` send the caller-supplied email address to the server without rejecting embedded CR/LF (`\r\n`) bytes. An address that contains a CR/LF is written verbatim onto the SMTP control connection, so the bytes after the CRLF are framed by the server as one or more **additional, standalone SMTP command lines**. A caller that passes an attacker-influenced sender or recipient address into `mail()`/`rcpt()` (or `vrfy()...
- **Fixed in:** 5.1.1

### aiosmtplib 3.0.2 (prod)

- **CVE:** PYSEC-2026-3805
- **Aliases:** CVE-2026-55558, GHSA-vxj7-4xrp-5vr4
- **Description:** ## Impact  When a connection is upgraded with STARTTLS, aiosmtplib reads the server's 220 go-ahead reply and immediately performs the TLS handshake without discarding any data still sitting in the receive buffer. Bytes the protocol read off the plaintext socket before the handshake survive across the plaintext→TLS boundary (the asyncio transport is swapped in place, so the protocol object and its buffer are reused), and are then parsed as though they had arrived inside the TLS session.  Who is a...
- **Fixed in:** 5.1.2

### black 24.10.0 (prod)

- **CVE:** PYSEC-2026-2121
- **Aliases:** GHSA-3936-cmfr-pm3m, CVE-2026-32274
- **Description:** Black is the uncompromising Python code formatter. Prior to 26.3.1, Black writes a cache file, the name of which is computed from various formatting options. The value of the --python-cell-magics option was placed in the filename without sanitization, which allowed an attacker who controls the value of this argument to write cache files to arbitrary file system locations. Fixed in Black 26.3.1.
- **Fixed in:** 26.3.1

### black 24.10.0 (prod)

- **CVE:** PYSEC-2026-2120
- **Aliases:** CVE-2026-31900, GHSA-v53h-f6m7-xcgm
- **Description:** Black is the uncompromising Python code formatter. Black provides a GitHub action for formatting code. This action supports an option, use_pyproject: true, for reading the version of Black to use from the repository pyproject.toml. A malicious pull request could edit pyproject.toml to use a direct URL reference to a malicious repository. This could lead to arbitrary code execution in the context of the GitHub Action. Attackers could then gain access to secrets or permissions available in the con...
- **Fixed in:** 26.3.0

### chromadb 1.5.1 (prod)

- **CVE:** PYSEC-2026-311
- **Aliases:** GHSA-f4j7-r4q5-qw2c, CVE-2026-45829
- **Description:** A pre-authentication, code injection vulnerability in version 1.0.0 or later of the ChromaDB Python project allows an unauthenticated attacker to run arbitrary code on the server by sending a malicious model repository and trust_remote_code set to true in the /api/v2/tenants/{tenant}/databases/{db}/collections endpoint.
- **Fixed in:** No fix version available

### chromadb 1.5.1 (prod)

- **CVE:** PYSEC-2026-3814
- **Aliases:** GHSA-36p7-vc44-83pf, CVE-2026-45833
- **Description:** A code injection vulnerability in version 0.4.17 or later of the ChromaDB Python project allows an authenticated attacker to run arbitrary code on the server by sending a malicious model repository and trust_remote_code set to true in the /api/v2/tenants/default_tenant/databases/default_database/collections/{collection_id} if they have the UPDATE_COLLECTION permission.
- **Fixed in:** No fix version available

### chromadb 1.5.1 (prod)

- **CVE:** PYSEC-2026-3815
- **Aliases:** GHSA-xph7-9rjv-w5fr, CVE-2026-45831
- **Description:** The SimpleRBACAuthorizationProvider authorization provider in versions 0.5.0 or later of the ChromaDB Python project evaluates whether a user holds a given permission but never checks which tenant, database, or collection that permission applies to allowing users to perform cross tenant actions.
- **Fixed in:** No fix version available

### chromadb 1.5.1 (prod)

- **CVE:** PYSEC-2026-3813
- **Aliases:** GHSA-2wm9-hf6c-p5cr, CVE-2026-45830
- **Description:** A lack of authorization validation in version 0.4.17 or later of the ChromaDB Python project allows any authenticated users to arbitrarily read, write, update, or delete data in any tenant's collection regardless of which tenant they belong to.
- **Fixed in:** No fix version available

### cryptography 45.0.7 (prod)

- **CVE:** PYSEC-2026-36
- **Aliases:** GHSA-p423-j2cm-9vmq, CVE-2026-39892
- **Description:** cryptography is a package designed to expose cryptographic primitives and recipes to Python developers. From 45.0.0 to before 46.0.7, if a non-contiguous buffer was passed to APIs which accepted Python buffers (e.g. Hash.update()), this could lead to buffer overflows. This vulnerability is fixed in 46.0.7.
- **Fixed in:** 46.0.7

### cryptography 45.0.7 (prod)

- **CVE:** PYSEC-2026-35
- **Aliases:** GHSA-m959-cc7f-wv43, CVE-2026-34073
- **Description:** cryptography is a package designed to expose cryptographic primitives and recipes to Python developers. Prior to version 46.0.6, DNS name constraints were only validated against SANs within child certificates, and not the "peer name" presented during each validation. Consequently, cryptography would allow a peer named bar.example.com to validate against a wildcard leaf certificate for *.example.com, even if the leaf's parent certificate (or upwards) contained an excluded subtree constraint for b...
- **Fixed in:** 46.0.6

### cryptography 45.0.7 (prod)

- **CVE:** PYSEC-2026-2141
- **Aliases:** GHSA-r6ph-v2qm-q3c2, CVE-2026-26007
- **Description:** cryptography is a package designed to expose cryptographic primitives and recipes to Python developers. Prior to 46.0.5, the public_key_from_numbers (or EllipticCurvePublicNumbers.public_key()), EllipticCurvePublicNumbers.public_key(), load_der_public_key() and load_pem_public_key() functions do not verify that the point belongs to the expected prime-order subgroup of the curve. This missing validation allows an attacker to provide a public key point P from a small-order subgroup. This can lead ...
- **Fixed in:** 46.0.5

### cryptography 45.0.7 (prod)

- **CVE:** PYSEC-2026-3552
- **Aliases:** CVE-2026-69247, GHSA-g6cj-pr64-35w5
- **Description:** ### Summary  `pkcs7_decrypt_der`, `pkcs7_decrypt_pem`, and `pkcs7_decrypt_smime` reported the outcome of decrypting a `RecipientInfo`'s `encryptedKey` in several distinguishable ways, one of which disclosed the exact length recovered from the RSA operation. The same distinction was also observable by timing. An application that decrypts attacker-supplied `EnvelopedData` and reflects the outcome gives the attacker a Bleichenbacher oracle against the content-encryption key.  Introduced in 44.0.0. ...
- **Fixed in:** 50.0.0

### cryptography 45.0.7 (prod)

- **CVE:** PYSEC-2026-3553
- **Aliases:** CVE-2026-69249, GHSA-jwv3-5hgf-82ww
- **Description:** ### Summary When resolving invalid certificate chains that include duplicate copies of self-signed certificates, the processing recursively invokes the same candidate, leading to an exponential blowup. Although the limitation that the chain depth cannot exceed a specified maximum depth prevents unbounded recursion and guarantees termination, an attacker-controlled certificate chain can lead the processing to easily take more than 5s to reject in testing. This amplification could form the basis f...
- **Fixed in:** 49.0.0

### cryptography 45.0.7 (prod)

- **CVE:** PYSEC-2026-3554
- **Aliases:** GHSA-m2h6-j472-rp4c, CVE-2026-69248
- **Description:** ### Summary If an intermediate constrained CA permits the DNS name `foo.example.com`, and the leaf certificate has a wildcard in its DNS SAN of `*.example.com`, python-cryptography's verifier accepts which allows escaping outside of the permitted names.  ### PoC  ``` #!/usr/bin/env python3 """Standalone PoC: pyca's DNSConstraint::matches admits a too-broad wildcard SAN.  Setup:   Sub-CA permitted constraint: dNSName = foo.example.com   Leaf SAN:                    dNSName = *.example.com Expecte...
- **Fixed in:** 49.0.0

### ecdsa 0.19.2 (prod)

- **CVE:** PYSEC-2026-1325
- **Aliases:** CVE-2024-23342, GHSA-wj6h-64fc-37mp
- **Description:** python-ecdsa has been found to be subject to a Minerva timing attack on the P-256 curve. Using the `ecdsa.SigningKey.sign_digest()` API function and timing signatures an attacker can leak the internal nonce which may allow for private key discovery. Both ECDSA signatures, key generation, and ECDH operations are affected. ECDSA signature verification is unaffected. The python-ecdsa project considers side channel attacks out of scope for the project and there is no planned fix.
- **Fixed in:** No fix version available

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3947
- **Aliases:** CVE-2026-67324, GHSA-v396-v7q4-x2qj
- **Description:** GitPython 3.1.50 fails to recognize joined short-option forms such as -u<value> (the short form of --upload-pack=<value>) when enforcing its default unsafe-option gate. When an application passes attacker-influenced clone options into Repo.clone_from(..., multi_options=..., allow_unsafe_options=False), an attacker can supply -u<helper> to bypass the gate that blocks --upload-pack/-u, causing Git to execute the specified helper command during clone. Fixed in 3.1.51.
- **Fixed in:** 3.1.51

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3984
- **Aliases:** CVE-2026-87819, GHSA-g5vv-9gxw-82hx
- **Description:** GitPython before 3.1.60 contains a regular expression denial of service vulnerability in Actor.name_email_regex that processes commit author and committer fields. Attackers can craft a commit object with a malformed author field containing an unterminated angle bracket to cause quadratic backtracking, exhausting CPU resources for over two minutes per commit access.
- **Fixed in:** 3.1.60

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3982
- **Aliases:** CVE-2026-87817, GHSA-239g-whfq-7xj9
- **Description:** GitPython before 3.1.60 fails to properly validate the git directory location, allowing attackers to impersonate the git directory using tracked files like gitdir, commondir, and HEAD. Attackers can execute arbitrary code by placing a malicious pre-commit hook in the tracked hooks directory that executes when a victim calls index.commit() on a cloned or opened repository.
- **Fixed in:** 3.1.60

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3981
- **Aliases:** GHSA-3rp5-jjmw-4wv2, CVE-2026-69097
- **Description:** GitPython before 3.1.53 fails to properly escape section names in git config files, allowing attackers to inject arbitrary configuration directives through malicious submodule names. Attackers can inject core.sshCommand or other dangerous config keys into the victim's .git/config via create_submodule or clone_from operations, achieving remote code execution when git performs ssh operations.
- **Fixed in:** 3.1.53

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3995
- **Aliases:** GHSA-fjr4-x663-mwxc, CVE-2026-73624
- **Description:** GitPython versions before 3.1.54 contain an arbitrary file overwrite vulnerability in the Diffable.diff method that fails to validate git options passed through kwargs. Attackers can supply the --output argument via the other parameter or output kwarg to write patch content to attacker-chosen file paths at process privilege level.
- **Fixed in:** 3.1.54

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3785
- **Aliases:** GHSA-7833-fr7j-v32q, CVE-2026-78675
- **Description:** GitPython before 3.1.59 fails to disable merge_includes when parsing .gitmodules, allowing attackers to disclose local file content by including arbitrary file paths via [include] directives. Attackers can craft a malicious .gitmodules file with include directives pointing to sensitive files; when repo.submodules is accessed, GitConfigParser raises MissingSectionHeaderError embedding the target file's first line verbatim in the exception message.
- **Fixed in:** 3.1.59

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3786
- **Aliases:** CVE-2026-78676, GHSA-284h-m62q-gf8w
- **Description:** GitPython before 3.1.59 fails to safely re-serialize multi-line git-config values during write operations, corrupting dormant quoted values into injected directives like core.hooksPath. Attackers can craft config files with embedded newlines that become live git directives after any unrelated GitPython config write, enabling arbitrary code execution via hook invocation.
- **Fixed in:** 3.1.59

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3783
- **Aliases:** CVE-2026-76221, GHSA-jm78-9fvv-mhgr
- **Description:** GitPython before 3.1.58 contains a config-name injection vulnerability in the option-name validator that allows attackers to forge arbitrary git-config directives by injecting equals signs, hash symbols, and whitespace into option names. Attackers can inject malicious option names like 'sshCommand = touch /tmp/RCE #' to execute arbitrary commands via core.sshCommand or core.hooksPath on the next git operation.
- **Fixed in:** 3.1.58

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3787
- **Aliases:** CVE-2026-78677, GHSA-8mcc-hrx5-hvxc
- **Description:** GitPython before 3.1.59 omits --separate-git-dir from unsafe_git_clone_options, allowing attackers to create arbitrary git directories outside the intended clone destination. Attackers can pass a separate_git_dir parameter to Repo.clone_from() or Repo.clone() to redirect repository metadata to an attacker-controlled filesystem path, enabling arbitrary directory creation and potential hook execution.
- **Fixed in:** 3.1.59

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3788
- **Aliases:** CVE-2026-78678, GHSA-5xxx-qhh7-9287
- **Description:** GitPython versions before 3.1.59 contain an incomplete denylist in the unsafe_git_revision_options guard that omits --contents and -S options, allowing attackers to read arbitrary files by passing these options to Repo.blame(). Attackers can supply revision values like --contents=/etc/passwd to leak file contents through the blame result returned to the caller.
- **Fixed in:** 3.1.59

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3784
- **Aliases:** GHSA-hmq2-w58f-27jc, CVE-2026-76222
- **Description:** GitPython before 3.1.58 fails to validate submodule names from .gitmodules files, allowing attackers to create Git repositories at arbitrary filesystem paths outside the intended clone directory. Attackers can craft malicious repositories with traversal sequences in submodule names that GitPython processes during submodule initialization, creating attacker-controlled Git repositories at escaped filesystem locations.
- **Fixed in:** 3.1.58

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3840
- **Aliases:** GHSA-9rj7-rf2p-w77r, CVE-2026-76218
- **Description:** ## Summary `Repo.init()` forwards `**kwargs` verbatim to `git init` with no unsafe-option guard and no `allow_unsafe_options` parameter. `git init --template=<dir>` copies `<dir>/hooks/*` into the new repo's `.git/hooks`, so an attacker-controlled `template` kwarg plants a hook that executes on the next git operation → arbitrary code execution. `--template` is already recognized as unsafe for clone (it is on `unsafe_git_clone_options`, and GHSA-6p8h-3wgx-97gf covers the clone path), but `Repo.in...
- **Fixed in:** 3.1.58

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3836
- **Aliases:** CVE-2026-67325, GHSA-2f96-g7mh-g2hx
- **Description:** ## Command injection via long-option prefix abbreviation bypassing `check_unsafe_options` (incomplete fix of CVE-2026-42215 / GHSA-rpm5-65cw-6hj4)  **Component:** gitpython-developers/GitPython (PyPI: GitPython) **Affected:** all versions carrying the 3.1.47 blocklist fix, through current `main` (verified at commit `20c5e275`, `3.1.50-42`) **Reporter:** hackkim  ### Summary  The 3.1.47 fix for CVE-2026-42215 blocks dangerous git options (`--upload-pack`, `--config`, `-c`, `-u` for clone; `--uplo...
- **Fixed in:** 3.1.51

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3838
- **Aliases:** CVE-2026-76219, GHSA-4gmw-gg2m-w46p
- **Description:** ## Summary `IndexFile.from_tree`, `IndexFile.reset` (→ from_tree) and `IndexFile.merge_tree` append caller-influenced treeish strings positionally to `git read-tree` with no unsafe-option guard, no `allow_unsafe_options` parameter, and no `--` separator. `git read-tree --index-output=<file>` writes the resulting index to an arbitrary path, and last-occurrence-wins lets an injected `--index-output` override the method's internal temp path — clobbering an arbitrary file with a valid git-index blob...
- **Fixed in:** 3.1.58

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3839
- **Aliases:** GHSA-956x-8gvw-wg5v, CVE-2026-67323
- **Description:** ## Summary  GitPython already know that --upload-pack / --exec are command-exec vectors, they are denylist in git/remote.py:535 and check by Git.check_unsafe_options() (git/cmd.py:963), the thing is this check him he is only call from fetch, pull, push and clone_from, everything else who build a git argv from caller values just go through, no check, three examples  ## Code analysis  Repo.archive (git/repo/base.py:1623) do self.git.archive("--", treeish, *path, **kwargs), the treeish is after the...
- **Fixed in:** 3.1.51

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3841
- **Aliases:** CVE-2026-76217, GHSA-hh9p-6wh2-4mfc
- **Description:** ## Summary  `IndexFile.remove()` and `Head.checkout()` forward `**kwargs` into `git rm` and `git checkout` with no guard. Passing `--pathspec-from-file=<file>` **together with `--pathspec-file-nul`** makes Git treat the whole file as a single NUL-delimited pathspec, and the unmatched-pathspec error quotes it verbatim. GitPython surfaces that through `GitCommandError.stderr`, so the entire contents of a caller-chosen file are returned to the caller in band.  This is the same primitive as Instance...
- **Fixed in:** 3.1.58

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3837
- **Aliases:** GHSA-3wxw-xv34-2frg, CVE-2026-78679
- **Description:** ## Summary `TagReference.create()` forwards a caller-influenced positional `reference` value into `git tag` without it ever being inspected by the unsafe-option guard, allowing an arbitrary file read (the file's contents are returned in-band as the annotated tag message). This is an incomplete-fix bypass of commit `3af0c251` (the fix for GHSA-3f7w-8rr8-f37f's tag instance).  ## Root Cause The fix `3af0c251` added `unsafe_git_tag_options = ["--file","-F"]` and a guard call, but the guard is `Git....
- **Fixed in:** 3.1.59

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3843
- **Aliases:** GHSA-wvpp-8hx9-p66j, CVE-2026-76220
- **Description:** ## Summary The `check_unsafe_options` guard can be bypassed on every guarded method (clone/clone_from, fetch/pull/push, ls_remote, iter_commits, blame, archive) by combining a single-character kwarg with `split_single_char_options=False`. The guard's candidate list omits the smuggled option, but `transform_kwarg` emits a JOINED `-n<value>` argv token that git parses as `--upload-pack=<cmd>`, yielding arbitrary command execution at the default `allow_unsafe_options=False`. This is an incomplete-f...
- **Fixed in:** 3.1.58

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3949
- **Aliases:** CVE-2026-73620, GHSA-3f7w-8rr8-f37f
- **Description:** GitPython before 3.1.57 fails to guard git option forwarding in IndexFile.checkout() and TagReference.create(), allowing attackers to pass unsafe options via kwargs. Attackers can use --prefix to overwrite arbitrary files with repository content or -F to read arbitrary files returned in-band.
- **Fixed in:** 3.1.57

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3951
- **Aliases:** CVE-2026-73622, GHSA-94p4-4cq8-9g67
- **Description:** GitPython before 3.1.55 fails to disable environment variable expansion in Remote.create() and Submodule.add() URL handling, allowing attackers to exfiltrate secrets by supplying URLs containing variable references. Attackers can craft URLs with environment variable tokens that are expanded into .git/config and .gitmodules, then transmitted to attacker-controlled hosts during fetch or pull operations.
- **Fixed in:** 3.1.55

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3953
- **Aliases:** CVE-2026-73625, GHSA-r9mr-m37c-5fr3
- **Description:** GitPython versions before 3.1.54 contain a remote code execution vulnerability in the check_unsafe_options guard that can be bypassed by smuggling git options inside single-character kwarg values. Attackers can supply crafted option dictionaries to clone_from, fetch, pull, push, ls_remote, iter_commits, blame, or archive methods to execute arbitrary OS commands via the --upload-pack parameter.
- **Fixed in:** 3.1.54

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3952
- **Aliases:** GHSA-6p8h-3wgx-97gf, CVE-2026-73623
- **Description:** GitPython before 3.1.54 contains an incomplete denylist in unsafe_git_clone_options that omits --template, allowing attackers to achieve arbitrary command execution during clone operations. Attackers can supply --template pointing to a directory containing malicious post-checkout hooks that execute when git clones the repository.
- **Fixed in:** 3.1.54

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3950
- **Aliases:** CVE-2026-73621, GHSA-p538-c434-8v24
- **Description:** GitPython before 3.1.56 contains an argument injection vulnerability in the Commit.count() method, which forwards keyword arguments to 'git rev-list' without the check_unsafe_options guard present in the sibling iter_items method. An attacker who can control options passed to Commit.count (e.g., via an application that forwards a user-supplied options dict) can supply output=<path>, causing 'git rev-list --output=<path>' to open and truncate the target file to zero bytes before revision parsing....
- **Fixed in:** 3.1.56

### gitpython 3.1.50 (prod)

- **CVE:** PYSEC-2026-3948
- **Aliases:** CVE-2026-73619, GHSA-539m-9xh6-q6rr
- **Description:** GitPython before 3.1.57 contains an incomplete denylist in the unsafe_git_archive_options guard that omits --add-file and --add-virtual-file options. Attackers can supply these options to Repo.archive() to read arbitrary files from the filesystem and include them in the returned archive.
- **Fixed in:** 3.1.57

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
- **Aliases:** GHSA-x24x-6cph-g679, CVE-2026-120506
- **Description:** When `orjson.dumps()` serializes nested arrays in its default compact format, the array contents can exhaust the space reserved for the closing brackets. In release builds, the serializer can then write `]` past the end of the output buffer and corrupt the heap.  Versions 3.10.6 through 3.13.0 are affected on all platforms. In the 3.8.x series, only the following PyPI wheels are affected.  - macOS and glibc-based Linux (manylinux), 3.8.4 through 3.8.9 - musl-based Linux (musllinux), 3.8.4 throug...
- **Fixed in:** No fix version available

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-2253
- **Aliases:** CVE-2026-54059, GHSA-8v84-f9pq-wr9x, BIT-pillow-2026-54059
- **Description:** Pillow is a Python imaging library. Prior to 12.3.0, PIL/PcfFontFile.py _load_bitmaps() read glyph dimensions from the PCF METRICS section and passed them directly to Image.frombytes() without calling Image._decompression_bomb_check(), allowing crafted PCF font data to cause excessive memory allocation. This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-2255
- **Aliases:** CVE-2026-55379, GHSA-45hq-cxwh-f6vc, BIT-pillow-2026-55379
- **Description:** Pillow is a Python imaging library. Prior to 12.3.0, PIL/BdfFontFile.py bdf_char() read the BBX width and height field from a BDF font file and passed attacker-controlled dimensions to Image.new() without calling Image._decompression_bomb_check(), bypassing Pillow's documented decompression bomb protection and allowing excessive memory allocation. This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-2257
- **Aliases:** GHSA-4x4j-2g7c-83w6, CVE-2026-55798
- **Description:** Pillow is a Python imaging library. Prior to 12.3.0, WindowsViewer.get_command() constructed a cmd.exe shell command by directly embedding a file path into an f-string without escaping and passed the result to subprocess.Popen(..., shell=True), allowing shell metacharacters in the file path to inject arbitrary cmd.exe commands. This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-2256
- **Aliases:** GHSA-phj9-mv4w-65pm, CVE-2026-55380, BIT-pillow-2026-55380
- **Description:** Pillow is a Python imaging library. Prior to 12.3.0, PIL/GdImageFile.py GdImageFile._open() read image dimensions from the GD 2.x header and stored them in self._size without calling Image._decompression_bomb_check(), allowing a crafted .gd file to trigger excessive C-heap allocation when loaded. This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-2254
- **Aliases:** BIT-pillow-2026-54060, GHSA-5x94-69rx-g8h2, CVE-2026-54060
- **Description:** Pillow is a Python imaging library. Prior to 12.3.0, PIL/FontFile.py FontFile.compile() assembled per-glyph images into a combined bitmap with Image.new("1", (xsize, ysize)) without calling Image._decompression_bomb_check(), allowing a font to trigger excessive allocation during conversion or saving. This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-3453
- **Aliases:** BIT-pillow-2026-59205, CVE-2026-59205, GHSA-9hw9-ch79-4vh6
- **Description:** Pillow is a Python imaging library. Prior to 12.3.0, Pillow's ImageCms.ImageCmsTransform.apply(im, imOut) API can trigger controlled native heap corruption when the caller supplies an output image whose mode does not match the transform's declared output mode. This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-3451
- **Aliases:** GHSA-6r8x-57c9-28j4, CVE-2026-59199, BIT-pillow-2026-59199
- **Description:** Pillow is a Python imaging library. Prior to 12.3.0, Pillow public image coordinate APIs can trigger a native heap out-of-bounds write when given coordinates near the signed 32-bit integer limits in Image.paste(), Image.crop(), or Image.alpha_composite(). This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-3452
- **Aliases:** CVE-2026-59203, GHSA-pg7v-jwj7-p798, BIT-pillow-2026-59203
- **Description:** Pillow is a Python imaging library. From 12.0.0 through 12.2.0, Pillow's EPS parser in PIL/EpsImagePlugin.py accepts a negative byte count in the %%BeginBinary directive, allowing a crafted EPS file to cause Image.open() to seek backwards to the same directive and parse it repeatedly in an infinite loop. This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-3454
- **Aliases:** BIT-pillow-2026-59197, CVE-2026-59197, GHSA-xj96-63gp-2gmr
- **Description:** Pillow is a Python imaging library. Prior to 12.3.0, Pillow's public rank-filter API can trigger a native heap out-of-bounds write when given a very large odd filter size because ImageFilter.RankFilter.filter() calls image.expand(size // 2, size // 2) before rank-filter size validation and ImagingExpand() computes output dimensions with unchecked signed int arithmetic. This issue is fixed in version 12.3.0.
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-3495
- **Aliases:** GHSA-jjj6-mw9f-p565, BIT-pillow-2026-59200, CVE-2026-59200
- **Description:** ### Summary `PdfParser.PdfStream.decode()` in Pillow's `PdfParser.py` calls `zlib.decompress()` with the `bufsize` parameter set to the value of the PDF stream's `Length` field, without any upper bound on the actual decompressed output size. Python's `zlib.decompress()` `bufsize` argument is an *initial output buffer hint*, not a maximum size limit — the function will expand memory until the full decompressed result is produced. A crafted PDF containing a FlateDecode-compressed stream decompress...
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-3496
- **Aliases:** GHSA-vjc4-5qp5-m44j, CVE-2026-59204, BIT-pillow-2026-59204
- **Description:** ### Summary `src/libImaging/Jpeg2KDecode.c:853` accumulates `total_component_width` across every tile in a JPEG2000 image instead of recomputing it per tile. That accumulated value is then used in the `tile_bytes` calculation at `src/libImaging/Jpeg2KDecode.c:868`, which can make the decoder grow `state->buffer` via `realloc` at `src/libImaging/Jpeg2KDecode.c:876` up to roughly one full image's decompressed size even when each tile is small. A crafted tiled JPEG2000 file can therefore force subs...
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-3494
- **Aliases:** BIT-pillow-2026-59198, CVE-2026-59198, GHSA-fj7v-r99m-22gq
- **Description:** ### Summary  Pillow's TGA RLE encoder reads past its row buffer when saving a mode `"1"` image. Adjacent process heap bytes can be copied into the generated TGA file.  The bug is reachable through the public save API:  ```python im.save(out, format="TGA", compression="tga_rle") ```  Older affected Pillow versions use the equivalent public option `rle=True`.  For mode `"1"`, Pillow allocates a packed row buffer of `ceil(width / 8)` bytes, but `ImagingTgaRleEncode()` treats the row as one full byt...
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-3493
- **Aliases:** CVE-2026-54058, GHSA-62p4-gmf7-7g93, BIT-pillow-2026-54058
- **Description:** ## Summary  When Pillow loads an uncompressed image whose tile uses the `raw` codec and a mode in `Image._MAPMODES`, and the image was opened **from a filename**, it memory-maps the file and builds the image's row pointers directly into the mapping via `PyImaging_MapBuffer` (`src/map.c`). The per-row spacing (`stride`) is taken from the tile arguments. `map.c` validates `offset + ysize*stride <= buffer_len` but **never checks that `stride` is at least the natural row width `xsize * pixelsize`**....
- **Fixed in:** 12.3.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4327
- **Aliases:** CVE-2026-112394, GHSA-4558-3h8r-v8xp
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, Pillow's P;2L and P;4L raw decoders can read past the end of an input buffer. ImagingRawDecode calculates a packed-pixel row size, while the unpackers read separately padded bit planes. A caller can supply a buffer and image dimensions whose accepted size is smaller than the unpacker's actual footprint. This can disclose up to three adjacent heap bytes in output pixels or crash the process. This issue is fixed in version 13.0.0.
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4328
- **Aliases:** GHSA-4rr5-89j8-mwwm, CVE-2026-112396
- **Description:** Pillow is a Python imaging library. From 11.3.0 until 13.0.0, Pillow has a heap use-after-free when libtiff rejects a tag while encoding TIFF data to an in-memory buffer. When an application saves attacker-influenced TIFF tags to BytesIO, libtiff can reject a tag during encoding in ImagingLibTiffEncode; the error path then frees the output buffer without closing or clearing the TIFF handle, and later cleanup flushes through the write callback into freed memory, which can crash the process and ma...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4326
- **Aliases:** GHSA-27h8-gf7j-v5hc, CVE-2026-112392
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, Pillow's rank-based filters can dereference invalid image storage for a zero-size image. ImagingExpand() allocates a non-empty output and then faults while replicating edges by reading the first pixel from empty input storage; ImagingRankFilter is never reached. An attacker can supply or cause creation of a zero-size image to an application that applies a rank, median, minimum, or maximum filter. This causes a native process crash. This issue ...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4339
- **Aliases:** CVE-2026-96639, GHSA-v9pv-5gc8-w2m6
- **Description:** Pillow is a Python imaging library. From 11.0.0 until 13.0.0, multi-frame loaders can retain an ImagingCore allocation created for a narrow frame mode while a later frame of the same dimensions changes the logical mode and decoder tiles to wider RGB or CMYK data. ImageFile.load_prepare() reuses the stale native storage because _im is non-null without verifying that its mode and size still match. Crafted PSD, MPO, DCX, or MIC frame transitions can then write wider pixels into the narrow allocatio...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4340
- **Aliases:** GHSA-4rm8-3hmm-39fg, CVE-2026-96641
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, PILfont text-width accumulation in src/_imaging.c checks positive glyph advances against INT_MAX but does not check negative advances against INT_MIN. Repeating a signed 16-bit advance of -32768 can therefore execute a signed C integer overflow in xsize += dx, producing a large positive width from a negative mathematical result. Applications that use getlength(), getsize(), or derived layout, quota, serialization, or allocation calculations ca...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4343
- **Aliases:** GHSA-9v9v-9qvf-h2hj, CVE-2026-96644
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0 on Windows, src/PIL/WmfImagePlugin.py passes unchecked 32-bit WMF or EMF dimensions to the native drawwmf handler in src/display.c. The handler sizes a DIB allocation from 16-bit-truncated bcWidth and bcHeight fields but copies pixel data using the original full dimensions. A crafted wide, short metafile can pass the pixel-count decompression-bomb check and make the Windows-only renderer read beyond the heap buffer, potentially disclosing memor...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4334
- **Aliases:** GHSA-pchr-8j38-3x4p, CVE-2026-112896
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, Pillow's TIFF encoder can read beyond a ColorMap buffer when retained TIFF metadata has a plane size inconsistent with BitsPerSample. A small TIFF can be opened normally and then retain a crafted ColorMap that is reused when the image is saved. An application that re-encodes the attacker's TIFF with libtiff can trigger the out-of-bounds read. This can disclose heap memory in the output or crash the process. This issue is fixed in version 13.0....
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4337
- **Aliases:** CVE-2026-96636, GHSA-p8hx-v2p6-rp84
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, MpoImageFile.seek() and DcxImageFile.seek() reparse later MPO or DCX frames and replace self._size without rerunning Image._decompression_bomb_check(). A crafted multi-frame image can use a tiny first frame to pass Image.open() and then declare an over-limit later frame. Normal frame iteration through seek(), load(), or ImageSequence.Iterator can decode that frame and commit hundreds of megabytes or more, causing memory-exhaustion denial of se...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4341
- **Aliases:** CVE-2026-96642, GHSA-3j72-p6qg-6xp7
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, the TarIO initializer in src/PIL/TarIO.py accepts a negative octal member size and computes a backward seek that returns to the same 512-byte header. When the requested member name does not match, the parser repeatedly reads that header, consumes a full CPU core, and never returns. TarIO is reached only when an application directly uses PIL.TarIO.TarIO rather than the default Image.open() path. This issue is fixed in version 13.0.0.
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4330
- **Aliases:** CVE-2026-112398, GHSA-5x8w-8jj5-q52h
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, Pillow's FlashPix JPEG-tile decoder can write decoded scanlines beyond the allocated tile buffer. FlashPix (FPX) JPEG decoding selects raw mode LA with two bytes per pixel, while an unrecognized JPEG mode can be decoded as JCS_UNKNOWN with four components, causing ImagingJpegDecode to write four-component scanlines into the two-byte tile buffer. An attacker can supply a crafted OLE2 FlashPix file to an application with the optional olefile dep...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4338
- **Aliases:** GHSA-g842-9rc4-69pw, CVE-2026-96637
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, SpiderImageFile.seek() in src/PIL/SpiderImagePlugin.py reparses a later SPIDER stack frame and replaces self._size without rerunning Image._decompression_bomb_check(). A tiny file can use a safe first frame to pass Image.open() and then declare very large dimensions in a later mode F frame. Loading that frame allocates approximately four bytes per attacker-declared pixel and can consume multiple gigabytes of memory. This issue is fixed in vers...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4335
- **Aliases:** CVE-2026-112901, GHSA-xgh8-jp6q-p5x8
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, Pillow's XBM header parser is vulnerable to regular-expression denial of service. In XbmImageFile._open, when an application calls Image.open() on a small crafted XBM file, XbmImagePlugin applies a backtracking expression to the attacker-controlled header before image dimensions are accepted, stalling a worker for minutes and denying service. This issue is fixed in version 13.0.0.
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4336
- **Aliases:** CVE-2026-114501, GHSA-654x-cwwv-5j9c
- **Description:** Pillow is a Python imaging library. From 11.2.1 until 13.0.0, Arrow export assumes that an image's rows are tightly contiguous and exports from im->blocks[0].ptr even when PILLOW_ALIGNMENT makes aligned_linesize include row padding or an aligned offset before the first row. The resulting Arrow buffer can include uninitialized padding, bytes preceding the first row, or stale heap contents from previously freed images. Applications that configure alignment and export images to Arrow can therefore ...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4331
- **Aliases:** CVE-2026-112402, GHSA-7mwm-ghpf-9vrm
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, Pillow can double free image memory when ImagingScaleAffine encounters a selective allocation failure. The affected fast path handles Transform.EXTENT or pure scale-and-translate Transform.AFFINE operations with the default NEAREST resampling. The output image allocation must succeed while the additional per-column lookup allocation fails, after which the error path deletes image storage that later cleanup releases again. An attacker who can d...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4332
- **Aliases:** CVE-2026-112403, GHSA-8g5g-8vmr-9782
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, Pillow's JPEG decoder can write a full-width scanline into a buffer sized for a requested draft scale. ImagingJpegDecode does not verify libjpeg's actual output width and component count after scaling is requested, and an 8-bit lossless SOF3 JPEG decoded by a build linked to libjpeg-turbo 3.x can ignore the requested downscaling geometry. An attacker can supply such a JPEG to an application that uses draft() or thumbnail() to request downscali...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4329
- **Aliases:** GHSA-58r4-6rv3-gfh8, CVE-2026-112397
- **Description:** Pillow is a Python imaging library. Prior to 13.0.0, Pillow's ImageMorph.MorphOp.apply() can access memory before a row buffer for a zero-width image. PPM and PGM input can create an image with width zero, and the native morphology routine indexes outrow[width - 1] without rejecting that geometry. An attacker can supply such an image to an application that applies a morphology operation. This can crash the process. This issue is fixed in version 13.0.0.
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4333
- **Aliases:** GHSA-cp9v-662q-vvx9, CVE-2026-112405
- **Description:** Pillow is a Python imaging library. From 12.0.0 until 13.0.0, Pillow's Image.merge() can dereference a null image8 plane. Validation skips the first input band, allowing a 32-bit integer or floating-point image backed by image32 storage to be merged as a narrower multiband image. A crafted IPTC file can reach this path when an application opens and loads it, or a caller can invoke Image.merge() directly with such a first band. This causes a native process crash. This issue is fixed in version 13...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4342
- **Aliases:** CVE-2026-96643, GHSA-g4qv-2jxx-769h
- **Description:** Pillow is a Python imaging library. From 11.0.0 until 13.0.0, Exif.load() in src/PIL/Image.py repeatedly slices the remaining EXIF data while it begins with the six-byte Exif header. src/PIL/PngImagePlugin.py accepts an uncapped PNG eXIf chunk, so a file filled with repeated headers causes a new shrinking copy on every iteration and quadratic CPU work. The condition is reachable through Image.getexif(), Image._getexif(), and ImageOps.exif_transpose(), including common photo-upload rotation workf...
- **Fixed in:** 13.0.0

### pillow 12.2.0 (prod)

- **CVE:** PYSEC-2026-4363
- **Aliases:** GHSA-xvh5-g6gv-559v, CVE-2026-112902
- **Description:** Pillow is a Python imaging library. In versions through 12.3.0, the libtiff TIFF encoder can pass arguments to  TIFFSetField()  that do not match libtiff’s definition of the corresponding tag. When an application saves attacker-controlled image metadata through this encoder, crafted tag values can cause invalid memory reads, copying process memory into the encoded output or crashing the process. Applications that return the encoded output to an attacker can disclose that memory. The issue is rea...
- **Fixed in:** 13.0.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3613
- **Aliases:** CVE-2026-59935, GHSA-g867-7843-wf8q
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to an infinite loop. This requires parsing the content stream of a page with a not terminated inline image, as done when extracting the page text for example. It only affects the ASCII85 and ASCIIHex filters.  ### Patches  This has been fixed in [pypdf==6.14.2](https://github.com/py-pdf/pypdf/releases/tag/6.14.2).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3892](https://githu...
- **Fixed in:** 6.14.2

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3610
- **Aliases:** GHSA-55h5-xmcq-c37v, CVE-2026-59937
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires cross-reference streams with repeated malformed cross-reference streams.  ### Patches  This has been fixed in [pypdf==6.14.0](https://github.com/py-pdf/pypdf/releases/tag/6.14.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3887](https://github.com/py-pdf/pypdf/pull/3887).
- **Fixed in:** 6.14.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3612
- **Aliases:** GHSA-5xf7-4p34-54qr, CVE-2026-59936
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to an infinite loop. This requires parsing the content stream of a page with a not terminated inline image, as done when extracting the page text for example.  ### Patches  This has been fixed in [pypdf==6.14.1](https://github.com/py-pdf/pypdf/releases/tag/6.14.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3891](https://github.com/py-pdf/pypdf/pull/3891).
- **Fixed in:** 6.14.1

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3611
- **Aliases:** GHSA-5qjq-93h5-hrgp, CVE-2026-59938
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory usage. This requires loading images where the declared size values are much too large compared to the actual data.  ### Patches  This has been fixed in [pypdf==6.14.0](https://github.com/py-pdf/pypdf/releases/tag/6.14.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3888](https://github.com/py-pdf/pypdf/pull/3888).
- **Fixed in:** 6.14.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3655
- **Aliases:** CVE-2026-71870, GHSA-fp3f-mc75-235c
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory consumption. This requires parsing the `/ToUnicode` entry of a font with unusually large values, for example during text extraction.  ### Patches  This has been fixed in [pypdf==6.15.0](https://github.com/py-pdf/pypdf/releases/tag/6.15.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3944](https://github.com/py-pdf/pypdf/pull/3944).
- **Fixed in:** 6.15.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3656
- **Aliases:** GHSA-fwg2-594c-jp42, CVE-2026-71852
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes and large memory consumption. This requires parsing the font width entries of a font with unusually large values, for example during text extraction.  ### Patches  This has been fixed in [pypdf==6.15.0](https://github.com/py-pdf/pypdf/releases/tag/6.15.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3946](https://github.com/py-pdf/pypdf/pull/3946).
- **Fixed in:** 6.15.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3912
- **Aliases:** CVE-2026-82398, GHSA-fc8x-2rww-xw9m
- **Description:** ### Impact An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires a call to `read_until_whitespace` with an input which does not have whitespace for a long time.  ### Patches This has been fixed in [pypdf==6.15.0](https://github.com/py-pdf/pypdf/releases/tag/6.15.0).  ### Workarounds If you cannot upgrade yet, consider applying the changes from PR [#3947](https://github.com/py-pdf/pypdf/pull/3947).
- **Fixed in:** 6.15.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3910
- **Aliases:** CVE-2026-84310, GHSA-23w6-3w8w-8484
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes and large memory consumption. This requires accessing the outlines of a document with either lots of entries or nested outlines with long re-used nesting paths.  ### Patches  This has been fixed in [pypdf==6.16.1](https://github.com/py-pdf/pypdf/releases/tag/6.16.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3966](https://github.com/py-pdf/pypdf/pull/3966).
- **Fixed in:** 6.16.1

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3911
- **Aliases:** CVE-2026-84311, GHSA-763m-79hh-57f2
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes and large memory consumption. This requires extracting the text of a page with lots of XForm objects, where some of them might be re-used.  ### Patches  This has been fixed in [pypdf==6.16.1](https://github.com/py-pdf/pypdf/releases/tag/6.16.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3966](https://github.com/py-pdf/pypdf/pull/3966).
- **Fixed in:** 6.16.1

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-3913
- **Aliases:** CVE-2026-84309, GHSA-jp53-mhqp-8xcg
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to an infinite loop. This requires a (usually writing) code path where `TreeObject.insert_child` is involved.  ### Patches  This has been fixed in [pypdf==6.16.0](https://github.com/py-pdf/pypdf/releases/tag/6.16.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#3964](https://github.com/py-pdf/pypdf/pull/3964).
- **Fixed in:** 6.16.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-4160
- **Aliases:** GHSA-w23x-9jrw-r45c, CVE-2026-103000
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory consumption. This requires accessing the page labels of a document with large alphabetical labels.  ### Patches  This has been fixed in [pypdf==6.19.0](https://github.com/py-pdf/pypdf/releases/tag/6.19.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4096](https://github.com/py-pdf/pypdf/pull/4096).
- **Fixed in:** 6.19.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-4153
- **Aliases:** GHSA-5jq2-8x83-x246, CVE-2026-102994
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires reading a PDF document with long indirect object headers, not terminated by whitespace.  ### Patches  This has been fixed in [pypdf==6.18.0](https://github.com/py-pdf/pypdf/releases/tag/6.18.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4055](https://github.com/py-pdf/pypdf/pull/4055).
- **Fixed in:** 6.18.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-4154
- **Aliases:** CVE-2026-102995, GHSA-fp3h-c4fm-7vvf
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory consumption. This requires parsing the `/ToUnicode` entry of a font with unusually large values, for example during text extraction.  ### Patches  This has been fixed in [pypdf==6.18.1](https://github.com/py-pdf/pypdf/releases/tag/6.18.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4071](https://github.com/py-pdf/pypdf/pull/4071).
- **Fixed in:** 6.18.1

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-4159
- **Aliases:** GHSA-v247-6f48-mgcj, CVE-2026-102999
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires accessing the embedded files through the dictionary-based API.  ### Patches  This has been fixed in [pypdf==6.19.0](https://github.com/py-pdf/pypdf/releases/tag/6.19.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4081](https://github.com/py-pdf/pypdf/pull/4081).
- **Fixed in:** 6.19.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-4156
- **Aliases:** CVE-2026-102997, GHSA-jw7q-gvrg-4vj3
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires a partially malformed `/FlateDecode` stream, where the byte-by-byte decompression is used.  ### Patches  This has been fixed in [pypdf==6.18.1](https://github.com/py-pdf/pypdf/releases/tag/6.18.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4073](https://github.com/py-pdf/pypdf/pull/4073).
- **Fixed in:** 6.18.1

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-4155
- **Aliases:** CVE-2026-102996, GHSA-g9cg-prrw-2r8q
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory consumption. This requires parsing the `/Widths` entry of a TrueType or Type1 fonts with unusually large values, for example during text extraction.  ### Patches  This has been fixed in [pypdf==6.18.1](https://github.com/py-pdf/pypdf/releases/tag/6.18.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4072](https://github.com/py-pdf/pypdf/pull/4072).
- **Fixed in:** 6.18.1

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-4158
- **Aliases:** GHSA-qv6h-rv94-w285, CVE-2026-102993
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to large memory consumption. This requires accessing the page labels of a document with large Roman numerals.  ### Patches  This has been fixed in [pypdf==6.17.0](https://github.com/py-pdf/pypdf/releases/tag/6.17.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4047](https://github.com/py-pdf/pypdf/pull/4047).
- **Fixed in:** 6.17.0

### pypdf 6.13.3 (prod)

- **CVE:** PYSEC-2026-4157
- **Aliases:** GHSA-php9-fj8v-98fj, CVE-2026-102998
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to long runtimes. This requires updating form field values with flattening enabled, which triggers appearance stream generation.  ### Patches  This has been fixed in [pypdf==6.19.0](https://github.com/py-pdf/pypdf/releases/tag/6.19.0).  ### Workarounds  If you cannot upgrade yet, consider applying the changes from PR [#4087](https://github.com/py-pdf/pypdf/pull/4087).
- **Fixed in:** 6.19.0

### pypdf 6.13.3 (prod)

- **CVE:** GHSA-5hx5-vpf9-5wcv
- **Aliases:** CVE-2026-113786
- **Description:** ### Impact  An attacker who uses this vulnerability can craft a PDF which leads to arbitrary image parsers being called. This requires loading an image which claims to use the `/DCTDecode` filter (JPEG data).  Users which do not have the optional *Pillow* dependency installed in their environment are not affected.  ### Patches  This has been fixed in [pypdf==6.21.1](https://github.com/py-pdf/pypdf/releases/tag/6.21.1).  ### Workarounds  If you cannot upgrade yet, consider applying the changes fr...
- **Fixed in:** 6.21.1

### pytest 8.4.0 (prod)

- **CVE:** PYSEC-2026-1845
- **Aliases:** GHSA-6w46-j5rx-g56g, CVE-2025-71176
- **Description:** pytest through 9.0.2 on UNIX relies on directories with the `/tmp/pytest-of-{user}` name pattern, which allows local users to cause a denial of service or possibly gain privileges.
- **Fixed in:** 9.0.3

### pytest 8.4.0 (dev)

- **CVE:** PYSEC-2026-1845
- **Aliases:** CVE-2025-71176, GHSA-6w46-j5rx-g56g
- **Description:** pytest through 9.0.2 on UNIX relies on directories with the `/tmp/pytest-of-{user}` name pattern, which allows local users to cause a denial of service or possibly gain privileges.
- **Fixed in:** 9.0.3

### python-jose 3.5.0 (prod)

- **CVE:** PYSEC-2026-4298
- **Aliases:** GHSA-3qf3-8w2g-rqmx, CVE-2026-85394
- **Description:** python-jose through 3.5.0 fails to properly validate asymmetric keys in HMAC initialization, accepting DER-encoded public keys that lack PEM armor or SSH prefixes. Attackers holding the service's public key can forge HS256 tokens that pass verification when algorithms are not explicitly restricted. This is an incomplete fix for CVE-2024-33663.
- **Fixed in:** No fix version available

### sentence-transformers 3.3.1 (prod)

- **CVE:** PYSEC-2026-4164
- **Aliases:** CVE-2026-68770, GHSA-jhr6-gm9c-rqjv
- **Description:** sentence-transformers contains a security control bypass vulnerability that allows attackers to achieve arbitrary code execution by exploiting a logic flaw in the import_module_class helper within sentence_transformers/util/misc.py, where the guard condition includes an 'or os.path.exists(model_name_or_path)' clause that satisfies the trust gate whenever the supplied path exists on the local filesystem, regardless of the trust_remote_code=False argument. Attackers who can control or influence th...
- **Fixed in:** 5.6.0

### starlette 0.52.1 (prod)

- **CVE:** PYSEC-2026-161
- **Aliases:** X41-2026-002, CVE-2026-48710, GHSA-86qp-5c8j-p5mr
- **Description:** Starlette reconstructs the requested URL based on the HTTP Host request header and requested path, but does not perform any validation of the Host header value. This allows attackers to inject paths into the host part, prepending the actual path. However, routing in Starlette is based on the actual request path. This inconsistent interpretation of HTTP requests may lead to issues such as authentication bypass when the authentication depends on the reconstructed URL’s path.
- **Fixed in:** 1.0.1

### starlette 0.52.1 (prod)

- **CVE:** PYSEC-2026-249
- **Aliases:** GHSA-82w8-qh3p-5jfq, CVE-2026-54283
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
- **Aliases:** CVE-2026-48817, GHSA-x746-7m8f-x49c
- **Description:** Starlette is a lightweight ASGI framework/toolkit. In versions 1.0.1 and below, when dispatching a request, HTTPEndpoint selects the handler by lowercasing the HTTP method and looking it up as an attribute with getattr, without restricting the lookup to a known set of HTTP verbs. When an HTTPEndpoint subclass is registered through Route(...) without an explicit methods= argument, the route does not constrain the method and every method reaches the endpoint. If a non-standard HTTP method whose lo...
- **Fixed in:** 1.1.0

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2025-217
- **Aliases:** CVE-2025-14929
- **Description:** Hugging Face Transformers X-CLIP Checkpoint Conversion Deserialization of Untrusted Data Remote Code Execution Vulnerability. This vulnerability allows remote attackers to execute arbitrary code on affected installations of Hugging Face Transformers. User interaction is required to exploit this vulnerability in that the target must visit a malicious page or open a malicious file.  The specific flaw exists within the parsing of checkpoints. The issue results from the lack of proper validation of ...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2025-214
- **Aliases:** CVE-2025-14926
- **Description:** Hugging Face Transformers SEW convert_config Code Injection Remote Code Execution Vulnerability. This vulnerability allows remote attackers to execute arbitrary code on affected installations of Hugging Face Transformers. User interaction is required to exploit this vulnerability in that the target must convert a malicious checkpoint.  The specific flaw exists within the convert_config function. The issue results from the lack of proper validation of a user-supplied string before using it to exe...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2025-218
- **Aliases:** CVE-2025-14930
- **Description:** Hugging Face Transformers GLM4 Deserialization of Untrusted Data Remote Code Execution Vulnerability. This vulnerability allows remote attackers to execute arbitrary code on affected installations of Hugging Face Transformers. User interaction is required to exploit this vulnerability in that the target must visit a malicious page or open a malicious file.  The specific flaw exists within the parsing of weights. The issue results from the lack of proper validation of user-supplied data, which ca...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2025-211
- **Aliases:** CVE-2025-14920
- **Description:** Hugging Face Transformers Perceiver Model Deserialization of Untrusted Data Remote Code Execution Vulnerability. This vulnerability allows remote attackers to execute arbitrary code on affected installations of Hugging Face Transformers. User interaction is required to exploit this vulnerability in that the target must visit a malicious page or open a malicious file.  The specific flaw exists within the parsing of model files. The issue results from the lack of proper validation of user-supplied...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2025-212
- **Aliases:** CVE-2025-14921
- **Description:** Hugging Face Transformers Transformer-XL Model Deserialization of Untrusted Data Remote Code Execution Vulnerability. This vulnerability allows remote attackers to execute arbitrary code on affected installations of Hugging Face Transformers. User interaction is required to exploit this vulnerability in that the target must visit a malicious page or open a malicious file.  The specific flaw exists within the parsing of model files. The issue results from the lack of proper validation of user-sup...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2025-213
- **Aliases:** CVE-2025-14924
- **Description:** Hugging Face Transformers megatron_gpt2 Deserialization of Untrusted Data Remote Code Execution Vulnerability. This vulnerability allows remote attackers to execute arbitrary code on affected installations of Hugging Face Transformers. User interaction is required to exploit this vulnerability in that the target must visit a malicious page or open a malicious file.  The specific flaw exists within the parsing of checkpoints. The issue results from the lack of proper validation of user-supplied d...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2025-215
- **Aliases:** CVE-2025-14927
- **Description:** Hugging Face Transformers SEW-D convert_config Code Injection Remote Code Execution Vulnerability. This vulnerability allows remote attackers to execute arbitrary code on affected installations of Hugging Face Transformers. User interaction is required to exploit this vulnerability in that the target must convert a malicious checkpoint.  The specific flaw exists within the convert_config function. The issue results from the lack of proper validation of a user-supplied string before using it to e...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2025-216
- **Aliases:** CVE-2025-14928
- **Description:** Hugging Face Transformers HuBERT convert_config Code Injection Remote Code Execution Vulnerability. This vulnerability allows remote attackers to execute arbitrary code on affected installations of Hugging Face Transformers. User interaction is required to exploit this vulnerability in that the target must convert a malicious checkpoint.  The specific flaw exists within the convert_config function. The issue results from the lack of proper validation of a user-supplied string before using it to ...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2026-2290
- **Aliases:** GHSA-fgcw-684q-jj6r, CVE-2026-5241
- **Description:** A vulnerability in the LightGlue model loading path of huggingface/transformers version 5.2.0 allows an attacker-controlled model repository to execute arbitrary code during model initialization. The issue arises because the `trust_remote_code` parameter, intended to prevent remote code execution, is overridden by untrusted serialized configuration data in a nested code path. Specifically, when loading a LightGlue model using `AutoModel.from_pretrained()` with `trust_remote_code=False`, the `Lig...
- **Fixed in:** No fix version available

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2026-2288
- **Aliases:** CVE-2026-1839, GHSA-69w3-r845-3855
- **Description:** A vulnerability in the HuggingFace Transformers library, specifically in the `Trainer` class, allows for arbitrary code execution. The `_load_rng_state()` method in `src/transformers/trainer.py` at line 3059 calls `torch.load()` without the `weights_only=True` parameter. This issue affects all versions of the library supporting `torch>=2.2` when used with PyTorch versions below 2.6, as the `safe_globals()` context manager provides no protection in these versions. An attacker can exploit this vul...
- **Fixed in:** 5.0.0

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2026-2289
- **Aliases:** GHSA-29pf-2h5f-8g72, CVE-2026-4372
- **Description:** A critical remote code execution vulnerability exists in all versions of the HuggingFace transformers library prior to version 5.3.0. The vulnerability allows an attacker to craft a malicious `config.json` file containing the `_attn_implementation_internal` field set to an attacker-controlled HuggingFace Hub repository ID. When a victim loads this model using the standard `AutoModelForCausalLM.from_pretrained()` API, the library downloads and executes arbitrary Python code from the attacker's re...
- **Fixed in:** 5.3.0

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2026-3929
- **Aliases:** GHSA-xrqw-3rrv-vx5w, CVE-2026-9856
- **Description:** A vulnerability in huggingface/transformers versions < 5.10.0 allows an attacker to perform arbitrary file writes via path traversal. The issue resides in the `save_pretrained()` methods of `PreTrainedTokenizerBase` and `ProcessorMixin`, where keys from the `chat_template` dictionary are used directly as filenames without proper validation. An attacker can exploit this by publishing a malicious Hugging Face Hub repository with a crafted `tokenizer_config.json` file. When a victim downloads and s...
- **Fixed in:** 5.10.0

### transformers 4.53.0 (prod)

- **CVE:** PYSEC-2026-4174
- **Aliases:** GHSA-x9r9-c232-4q39, CVE-2026-80047
- **Description:** A vulnerability in Hugging Face Transformers (versions 4.49.0, <= 5.8.1) allows remote Python files to be written to local disk without user consent when using GenerativePreTrainedModel.load_custom_generate(). The function fetches and caches a remote module file before performing the required trust_remote_code consent check, inverting the security model enforced by other code-loading paths (such as AutoConfig, AutoModel, and AutoTokenizer). As a result, attacker‑controlled Python code from custo...
- **Fixed in:** No fix version available

### urllib3 2.0.7 (prod)

- **CVE:** PYSEC-2026-141
- **Aliases:** CVE-2026-44431, GHSA-qccp-gfcp-xxvc
- **Description:** urllib3 is an HTTP client library for Python. From 1.23 to before 2.7.0, cross-origin redirects followed from the low-level API via ProxyManager.connection_from_url().urlopen(..., assert_same_host=False) still forward these sensitive headers. This vulnerability is fixed in 2.7.0.
- **Fixed in:** 2.7.0

### urllib3 2.0.7 (prod)

- **CVE:** PYSEC-2026-1999
- **Aliases:** GHSA-pq67-6m6q-mj2v, CVE-2025-50181
- **Description:** urllib3 handles redirects and retries using the same mechanism, which is controlled by the `Retry` object. The most common way to disable redirects is at the request level, as follows:  ```python resp = urllib3.request("GET", "https://httpbin.org/redirect/1", redirect=False) print(resp.status) # 302 ```  However, it is also possible to disable redirects, for all requests, by instantiating a `PoolManager` and specifying `retries` in a way that disable redirects:  ```python import urllib3  http = ...
- **Fixed in:** 2.5.0

### urllib3 2.0.7 (prod)

- **CVE:** PYSEC-2026-1998
- **Aliases:** CVE-2025-66418, GHSA-gm62-xv2j-4w53
- **Description:** ## Impact  urllib3 supports chained HTTP encoding algorithms for response content according to RFC 9110 (e.g., `Content-Encoding: gzip, zstd`).  However, the number of links in the decompression chain was unbounded allowing a malicious server to insert a virtually unlimited number of compression steps leading to high CPU usage and massive memory allocation for the decompressed data.   ## Affected usages  Applications and libraries using urllib3 version 2.5.0 and earlier for HTTP requests to untr...
- **Fixed in:** 2.6.0

### urllib3 2.0.7 (prod)

- **CVE:** PYSEC-2026-1995
- **Aliases:** CVE-2024-37891, GHSA-34jh-p97f-mpxf
- **Description:** When using urllib3's proxy support with `ProxyManager`, the `Proxy-Authorization` header is only sent to the configured proxy, as expected.  However, when sending HTTP requests *without* using urllib3's proxy support, it's possible to accidentally configure the `Proxy-Authorization` header even though it won't have any effect as the request is not using a forwarding proxy or a tunneling proxy. In those cases, urllib3 doesn't treat the `Proxy-Authorization` HTTP header as one carrying authenticat...
- **Fixed in:** 1.26.19, 2.2.2

### urllib3 2.0.7 (prod)

- **CVE:** PYSEC-2026-1994
- **Aliases:** CVE-2025-66471, GHSA-2xpw-w6gg-jr37
- **Description:** ### Impact  urllib3's [streaming API](https://urllib3.readthedocs.io/en/2.5.0/advanced-usage.html#streaming-and-i-o) is designed for the efficient handling of large HTTP responses by reading the content in chunks, rather than loading the entire response body into memory at once.  When streaming a compressed response, urllib3 can perform decoding or decompression based on the HTTP `Content-Encoding` header (e.g., `gzip`, `deflate`, `br`, or `zstd`). The library must read compressed data from the ...
- **Fixed in:** 2.6.0

### urllib3 2.0.7 (prod)

- **CVE:** PYSEC-2026-1996
- **Aliases:** CVE-2026-21441, GHSA-38jv-5279-wg99
- **Description:** ### Impact  urllib3's [streaming API](https://urllib3.readthedocs.io/en/2.6.2/advanced-usage.html#streaming-and-i-o) is designed for the efficient handling of large HTTP responses by reading the content in chunks, rather than loading the entire response body into memory at once.  urllib3 can perform decoding or decompression based on the HTTP `Content-Encoding` header (e.g., `gzip`, `deflate`, `br`, or `zstd`). When using the streaming API, the library decompresses only the necessary bytes, enab...
- **Fixed in:** 2.6.3

### urllib3 2.0.7 (prod)

- **CVE:** PYSEC-2026-4177
- **Aliases:** CVE-2026-97689, GHSA-vxq7-64xx-v4gw
- **Description:** ## Impact  urllib3's [streaming API](https://urllib3.readthedocs.io/en/2.7.0/advanced-usage.html#streaming-and-i-o) is designed for efficiently handling large HTTP responses by reading the content in chunks, rather than loading the entire response body into memory at once. When decoding a [chunked-transfer-encoded response](https://httpwg.org/specs/rfc9112.html#chunked.encoding), this API reads each chunk's size field by buffering until it sees `\n` or EOF.  A malicious HTTP server can return `T...
- **Fixed in:** 2.8.0

### urllib3 2.0.7 (prod)

- **CVE:** PYSEC-2026-4175
- **Aliases:** CVE-2026-97687, GHSA-8988-9cw3-xx77
- **Description:** ## Impact  urllib3 supports configuring TLS independently for an HTTPS proxy and the target server.  `proxy_ssl_context`, `proxy_assert_hostname`, and `proxy_assert_fingerprint` configure the TLS connection to the proxy. `ssl_context` and the other target-specific TLS parameters configure the connection to the target server.  In urllib3 versions 1.26.0 through 2.7.0, these configurations were not consistently separated. Depending on the proxy mode, urllib3 could:  1. Ignore `proxy_ssl_context` a...
- **Fixed in:** 2.8.0
