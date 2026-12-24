// The API client against a fake network: what the user is told, and what is sent.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { Api } from '../api'

let api: Api
const network = vi.fn<typeof fetch>()
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'X-Request-Id': 'abc' } })

beforeEach(async () => {
  network.mockReset()
  vi.stubGlobal('fetch', network)
  vi.stubEnv('VITE_USE_MOCKS', 'false')
  vi.resetModules()
  api = (await import('../api')).api
})

describe('api client', () => {
  it('sends only the details that were given', async () => {
    network.mockResolvedValue(json({}))
    await api.analysis('P012', { age: null, sex: 'Female' }, { explain: false })
    expect(network.mock.calls[0][0]).toBe('/api/patients/P012/analysis?sex=Female&explain=false&lang=en')
  })

  it('retries a dropped connection once, but never resends a chat message', async () => {
    network.mockRejectedValueOnce(new TypeError('dropped')).mockResolvedValueOnce(json([]))
    await expect(api.patients()).resolves.toEqual([])
    network.mockReset().mockRejectedValue(new TypeError('dropped'))
    await expect(api.chat({ patient_id: 'P004', report_text: null, message: 'hi', age: null, sex: null })).rejects.toMatchObject({ code: 'network_error' })
    expect(network).toHaveBeenCalledTimes(1)
  })

  it('says how long to wait when rate limited', async () => {
    network.mockResolvedValue(json({ error: 'slow down', code: 'rate_limited', retry_after: 7 }, 429))
    await expect(api.patients()).rejects.toMatchObject({ message: 'Please wait a moment — try again in 7 s.', retryAfter: 7, requestId: 'abc' })
  })

  it('never shows the server’s own words for a 500, or a proxy’s HTML page', async () => {
    network.mockResolvedValue(json({ error: 'KeyError: secret', code: 'internal_error' }, 500))
    await expect(api.patients()).rejects.toMatchObject({ message: 'Something went wrong on our side. Please try again.' })
    network.mockResolvedValue(new Response('<html>', { status: 502 }))
    await expect(api.patients()).rejects.toMatchObject({ code: 'internal_error', status: 502 })
  })

  it('passes on why two reports cannot be compared', async () => {
    const report = { patient_id: 'P004', report_text: null, age: null, sex: null }
    network.mockResolvedValue(json({ error: 'These two reports belong to different patients.', code: 'different_patients' }, 422))
    await expect(api.compare({ current: report, earlier: report }, 'ur')).rejects.toMatchObject({ message: 'These two reports belong to different patients.' })
    expect(network.mock.calls[0][0]).toBe('/api/compare?lang=ur')
  })

  it('names the exported file as the server does, and reads errors from it', async () => {
    const report = { patient_id: 'P004', report_text: null, age: null, sex: null }
    network.mockResolvedValue(new Response('a,b', { headers: { 'Content-Disposition': 'attachment; filename="lab-results-P004.csv"' } }))
    const file = await api.exportReport(report, 'csv')
    expect(file.name).toBe('lab-results-P004.csv')
    expect(await file.content.text()).toBe('a,b')
    network.mockResolvedValue(json({ error: 'No such patient.', code: 'not_found' }, 404))
    await expect(api.exportReport(report, 'csv')).rejects.toMatchObject({ message: 'No such patient.' })
  })
})
