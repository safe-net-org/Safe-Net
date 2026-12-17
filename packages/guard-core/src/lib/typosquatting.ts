import { TOP_RU_BRANDS } from '../shared/brands'
import { splitDomain } from '../shared/domain'
import { levenshtein, transliterate } from '../shared/text'

export interface TyposquatResult {
	isTyposquat: boolean
	nearestBrand: string
	distance: number
}

function extractCoreDomain(hostname: string): string {
	return splitDomain(hostname.replace(/^www\./, '')).sld
}

/**
 * Detects typosquatting against the brand list. The core label is phonetically
 * transliterated first (so a Cyrillic-spoofed `sbербank` compares as
 * `sberbank` against the Latin brand list). An exact match returns
 * `isTyposquat: false` — exact Cyrillic spoofs are handled separately by
 * the brand-impersonation detector.
 *
 * Fuzzy Levenshtein matching is restricted to brands of length >= 6 (threshold 1
 * for 6-char brands, 2 for 7+ char brands) to avoid flagging common dictionary
 * words (`main.ru` vs `mail`, `stream.com` vs `steam`, `credit.ru` vs `reddit`).
 */
export function detectTyposquatting(hostname: string): TyposquatResult {
	const rawCore = extractCoreDomain(hostname).toLowerCase()
	const core = transliterate(rawCore).toLowerCase().replace(/[^a-z0-9]/g, '')

	let minDistance = Infinity
	let nearestBrand = ''

	for (const brand of TOP_RU_BRANDS) {
		if (core === brand) {
			return { isTyposquat: false, nearestBrand: brand, distance: 0 }
		}
		if (brand.length < 6) continue
		const dist = levenshtein(core, brand)
		if (dist < minDistance) {
			minDistance = dist
			nearestBrand = brand
		}
	}

	if (!nearestBrand) {
		return { isTyposquat: false, nearestBrand: '', distance: 999 }
	}

	const threshold = nearestBrand.length === 6 ? 1 : 2
	const isTyposquat = minDistance <= threshold && minDistance > 0 && core.length >= 5

	return { isTyposquat, nearestBrand, distance: minDistance }
}
