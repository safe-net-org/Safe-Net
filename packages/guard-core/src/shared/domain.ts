/**
 * Pure, dependency-free domain parsing with a compact multi-label Public Suffix
 * List. Keeps `@safe-net/guard-core` zero-dep while avoiding naive `slice(-2)`
 * failures on `.co.uk`, `.gov.ru`, `.msk.ru`, etc.
 */

export const MULTI_LABEL_PUBLIC_SUFFIXES = new Set([
	'co.uk', 'org.uk', 'ac.uk', 'gov.uk', 'me.uk', 'net.uk',
	'com.ru', 'org.ru', 'net.ru', 'gov.ru', 'msk.ru', 'spb.ru',
	'edu.ru', 'ac.ru', 'mil.ru', 'int.ru', 'pp.ru',
	'com.ua', 'org.ua', 'net.ua', 'gov.ua', 'kiev.ua',
	'com.au', 'org.au', 'net.au', 'gov.au', 'edu.au',
	'co.jp', 'ne.jp', 'or.jp', 'go.jp', 'ac.jp',
	'com.br', 'org.br', 'gov.br',
	'com.cn', 'org.cn', 'gov.cn',
	'co.in', 'org.in', 'gov.in',
	'com.tr', 'org.tr', 'gov.tr',
	'co.nz', 'co.za', 'com.mx', 'com.ar', 'com.sg', 'com.hk',
	'com.tw', 'co.kr', 'co.il', 'com.pl', 'eu.org',
])

export interface DomainParts {
	subdomains: string[]
	sld: string
	tld: string
	registrableDomain: string
}

export function splitDomain(hostname: string): DomainParts {
	const cleaned = hostname.toLowerCase().replace(/\.+$/, '')
	const parts = cleaned.split('.').filter(Boolean)

	if (parts.length <= 1) {
		return {
			subdomains: [],
			sld: parts[0] ?? '',
			tld: '',
			registrableDomain: parts[0] ?? '',
		}
	}

	if (parts.length >= 3) {
		const lastTwo = `${parts[parts.length - 2]}.${parts[parts.length - 1]}`
		if (MULTI_LABEL_PUBLIC_SUFFIXES.has(lastTwo)) {
			const sld = parts[parts.length - 3]
			return {
				subdomains: parts.slice(0, -3),
				sld,
				tld: lastTwo,
				registrableDomain: `${sld}.${lastTwo}`,
			}
		}
	}

	const sld = parts[parts.length - 2]
	const tld = parts[parts.length - 1]
	return {
		subdomains: parts.slice(0, -2),
		sld,
		tld,
		registrableDomain: `${sld}.${tld}`,
	}
}
