// Checks that web pages answer. Needs Node.js 18 or later.
// Usage: node site-check.js https://cloudschool.ai https://sitemap.cloudschool.ai
const urls = process.argv.slice(2);

async function check(url) {
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(10_000) });
    return { url, status: response.status, ok: response.ok };
  } catch (error) {
    return { url, status: error.name, ok: false };
  }
}

Promise.all(urls.map(check)).then((results) => {
  console.table(results);
  process.exitCode = results.every((r) => r.ok) ? 0 : 1;
});
