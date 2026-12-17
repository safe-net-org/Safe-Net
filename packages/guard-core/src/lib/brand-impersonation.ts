import {
	GENERIC_SUBDOMAIN_BRANDS,
	OFFICIAL_BRAND_DOMAINS,
	TOP_RU_BRANDS,
} from '../shared/brands'
import { splitDomain } from '../shared/domain'
import { hasCyrillic, transliterate } from '../shared/text'

export interface BrandImpersonationResult {
	brandImpersonation: boolean
	impersonatedBrand: string
	impersonationDetail: string | null
}

const BRAND_SET = new Set<string>(TOP_RU_BRANDS)

function toLatinCore(label: string): string {
	return transliterate(label).toLowerCase().replace(/[^a-z0-9]/g, '')
}

/**
 * Detects deliberate brand impersonation that the visual homoglyph detector
 * misses:
 *   1. An exact brand written in Cyrillic — `сбербанк` → `sberbank`.
 *   2. A real brand placed in a sub-domain while the registrable domain is
 *      something else — `sberbank.secure-login.ru`.
 */
export function detectBrandImpersonation(
	unicodeHost: string,
): BrandImpersonationResult {
	const normalizedHost = unicodeHost.replace(/^www\./, '')
	const { subdomains, sld, tld, registrableDomain } = splitDomain(normalizedHost)

	// Case 1 — exact brand spelled with Cyrillic letters on a non-official domain.
	// Legitimate official Cyrillic `.рф` domains (e.g. госуслуги.рф, почта.рф)
	// are exempt; Cyrillic brand labels on Latin TLDs (сбербанк.com) are caught.
	if (hasCyrillic(sld) && !OFFICIAL_BRAND_DOMAINS.has(registrableDomain)) {
		const latinCore = toLatinCore(sld)
		if (BRAND_SET.has(latinCore)) {
			return {
				brandImpersonation: true,
				impersonatedBrand: latinCore,
				impersonationDetail: `Домен «${sld}» кириллицей читается как «${latinCore}» — подмена бренда`,
			}
		}
	}

	// Case 2 — brand used as a sub-domain, real domain is elsewhere.
	//
	// Skipped when the registrable domain is itself an official brand domain
	// (`mail.google.com`, `login.microsoft.com`) or when the subdomain is a
	// generic infrastructure label like `mail` (`mail.hse.ru`, `mail.msu.ru`).
	if (subdomains.length > 0 && !OFFICIAL_BRAND_DOMAINS.has(registrableDomain)) {
		for (const lbl of subdomains) {
			const core = toLatinCore(lbl)
			if (BRAND_SET.has(core) && !GENERIC_SUBDOMAIN_BRANDS.has(core)) {
				return {
					brandImpersonation: true,
					impersonatedBrand: core,
					impersonationDetail: `Бренд «${core}» в поддомене, реальный домен — «${sld}.${tld}»`,
				}
			}
		}
	}

	return {
		brandImpersonation: false,
		impersonatedBrand: '',
		impersonationDetail: null,
	}
}
