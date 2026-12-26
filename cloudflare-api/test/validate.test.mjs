import test from "node:test";
import assert from "node:assert";
import { validatePublicUrl } from "../src/index.js";
test("blocks private/metadata", () => {
  for (const u of ["http://127.0.0.1/","http://10.0.0.1/","http://192.168.1.1/","http://169.254.169.254/latest/meta-data/","http://localhost:8080/","https://[::1]/","ftp://example.com/","https://user:pass@example.com/","https://example.com:8443/"])
    assert.ok(validatePublicUrl(u).error, u);
});
test("allows public", () => {
  assert.equal(validatePublicUrl("https://exploreworld.ir").url.hostname, "exploreworld.ir");
});
