import type { EvalReport, PackSummary, SessionState, SourceClause } from './types'

async function checkJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const err = await res.text()
    throw new Error(err || `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  listPacks: () => fetch('/api/packs').then(checkJson<PackSummary[]>),
  createSession: (pack_id: string, language: string) =>
    fetch('/api/sessions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pack_id, language }),
    }).then(checkJson<SessionState>),
  updateLanguage: (sessionId: string, language: string) =>
    fetch(`/api/sessions/${sessionId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ language }),
    }).then(checkJson<SessionState>),
  sendTurn: (sessionId: string, text: string, language: string, source_type = 'user_text') =>
    fetch(`/api/sessions/${sessionId}/turn`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, language, source_type }),
    }).then(checkJson<SessionState>),
  sendVoiceFixture: async (sessionId: string, fileName: string, clientTranscript: string, language: string) => {
    const wavRes = await fetch(`/api/audio-fixtures/${encodeURIComponent(fileName)}`)
    const blob = await wavRes.blob()
    const fd = new FormData()
    fd.append('audio', blob, fileName)
    fd.append('client_transcript', clientTranscript)
    fd.append('language', language)
    return fetch(`/api/sessions/${sessionId}/voice`, { method: 'POST', body: fd }).then(
      checkJson<{ asr: { audio_quality: { quality_status: string; estimated_snr_db?: number; guidance_en?: string; guidance_hi_en?: string }; confidence: number }; asr_ms: number; state: SessionState }>
    )
  },
  updateFact: (sessionId: string, fact_key: string, value?: unknown, confirm = true) =>
    fetch(`/api/sessions/${sessionId}/fact`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fact_key, value: value ?? null, confirm }),
    }).then(checkJson<SessionState>),
  resolveConflict: (sessionId: string, fact_key: string, chosen_value: unknown) =>
    fetch(`/api/sessions/${sessionId}/resolve-conflict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ fact_key, chosen_value }),
    }).then(checkJson<SessionState>),
  uploadEvidence: (sessionId: string, docType: string, file: File) => {
    const fd = new FormData()
    fd.append('doc_type', docType)
    fd.append('file', file)
    return fetch(`/api/sessions/${sessionId}/evidence`, { method: 'POST', body: fd }).then(checkJson<SessionState>)
  },
  uploadFixture: async (sessionId: string, docType: string, fileName: string) => {
    const fRes = await fetch(`/api/fixtures/${encodeURIComponent(fileName)}`)
    const blob = await fRes.blob()
    const mime = fileName.endsWith('.pdf') ? 'application/pdf' : 'image/png'
    const file = new File([blob], fileName, { type: mime })
    return api.uploadEvidence(sessionId, docType, file)
  },
  searchSources: (sessionId: string, q: string) =>
    fetch(`/api/sessions/${sessionId}/sources/search?q=${encodeURIComponent(q)}`).then(checkJson<SourceClause[]>),
  getArtifactJson: (sessionId: string) =>
    fetch(`/api/sessions/${sessionId}/artifact.json`).then(checkJson<Record<string, unknown>>),
  getLatestEval: () => fetch('/api/eval/latest').then(checkJson<EvalReport>),
}
