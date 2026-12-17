const REDACTED_QUERY_VALUE = 'x'

/**
 * True for loopback, RFC1918 private IPs, and non-public intranet hostnames
 * that must never be leaked to third-party Threat Intelligence or remote ML APIs.
 */
export function isPrivateOrLocalHost(rawHostname: string): boolean {
  const host = rawHostname.toLowerCase().replace(/^\[|\]$/g, '').replace(/\.+$/, '')
  if (!host) return true
  if (
    host === 'localhost'
    || host === '::1'
    || host.endsWith('.localhost')
    || host.endsWith('.local')
    || host.endsWith('.lan')
    || host.endsWith('.internal')
    || host.endsWith('.home.arpa')
  ) {
    return true
  }
  const ipv4 = host.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/)
  if (ipv4) {
    const [a, b] = [Number(ipv4[1]), Number(ipv4[2])]
    if (a === 10 || a === 127 || a === 0) return true
    if (a === 192 && b === 168) return true
    if (a === 172 && b >= 16 && b <= 31) return true
    if (a === 169 && b === 254) return true
  }
  return false
}

/**
 * Produces the least-data URL that still keeps useful phishing features:
 * scheme, host, port, path, query parameter names, and parameter count.
 *
 * Credentials, every query value, and the fragment are removed before the
 * value crosses the extension boundary. Null means the input is not an
 * absolute HTTP(S) URL and must never be transmitted.
 */
export function sanitizeUrlForMl(rawUrl: string): string | null {
  try {
    const sanitized = new URL(rawUrl)
    if (!['http:', 'https:'].includes(sanitized.protocol) || !sanitized.hostname) {
      return null
    }

    sanitized.username = ''
    sanitized.password = ''
    sanitized.hash = ''

    const redactedQuery = new URLSearchParams()
    for (const [name] of sanitized.searchParams) {
      redactedQuery.append(name, REDACTED_QUERY_VALUE)
    }
    sanitized.search = redactedQuery.toString()

    return sanitized.toString()
  } catch {
    return null
  }
}
