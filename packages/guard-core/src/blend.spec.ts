import { describe, expect, it } from 'bun:test'
import { analyzeUrl, blendWithMl, riskLevelForScore, scoreUrl } from './index'

/**
 * These mirror ml-service/scripts/test_scoring.py. The blend must reach the
 * same verdict in TypeScript (extension) and Python (service) from the same
 * inputs — that is the whole point of it being one function.
 */
function local(url: string) {
	return scoreUrl(url, analyzeUrl(url))
}

describe('blendWithMl', () => {
	it('uses the same verdict at every score boundary as local rules', () => {
		for (const [score, level] of [
			[30, 'safe'], [31, 'suspicious'], [39, 'suspicious'],
			[40, 'suspicious'], [69, 'suspicious'], [70, 'danger'],
			[71, 'danger'],
		] as const) {
			expect(riskLevelForScore(score)).toBe(level)
		}
	})
	it('lets rules override a nervous net on a known brand', () => {
		// BERT screams phishing at Gmail; the rules recognise the brand and win.
		const result = blendWithMl(local('https://mail.google.com'), 0.98)
		expect(result.level).toBe('safe')
		expect(result.score).toBeLessThanOrEqual(20)
		expect(result.method).toBe('rule-override')
	})

	it('does the same for a plain known brand', () => {
		expect(blendWithMl(local('https://ozon.ru'), 0.99).level).toBe('safe')
		expect(blendWithMl(local('https://github.com'), 0.9).level).toBe('safe')
	})

	it('never lets the net argue a homograph down', () => {
		const result = blendWithMl(local('https://sberbа nk.ru/login'.replace(' ', '')), 0.0)
		expect(result.level).toBe('danger')
		expect(result.method).toBe('rule-override')
	})

	it('keeps leet-squatting dangerous regardless of the net', () => {
		expect(blendWithMl(local('https://paypa1.com'), 0.1).level).toBe('danger')
		expect(blendWithMl(local('https://micros0ft-alerts.com'), 0.1).level).toBe(
			'danger'
		)
	})

	it('trusts the net in the uncertain middle', () => {
		// A domain with no rule signal but a confident net verdict still rises.
		const result = blendWithMl(local('https://some-unknown-domain-xyz.com'), 0.95)
		expect(['ml', 'blend']).toContain(result.method)
		expect(result.score).toBeGreaterThan(40)
	})

	it('does not cap a TLD-swap domain down to safe when ML flags it', () => {
		// Regression: `gosuslugi.top` used to match registrableIsBrand by SLD alone
		// and get capped down to 20 (safe) even when BERT returned 0.99.
		const result = blendWithMl(local('https://gosuslugi.top'), 0.99)
		expect(result.level).toBe('danger')
		expect(result.score).toBeGreaterThanOrEqual(70)
		expect(result.method).not.toBe('rule-override')
	})

	it('stays calm when both agree it is fine', () => {
		const result = blendWithMl(local('https://developer.mozilla.org'), 0.02)
		expect(result.level).toBe('safe')
	})
})
