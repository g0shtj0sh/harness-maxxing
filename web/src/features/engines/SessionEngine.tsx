// An engine per session (server: engines/per_session.py, PUT /api/sessions/<id>/engine).
// The model menu under the composer gets an "Engine" section: Default (the topic's, else Harness's) then each ready
// engine. The next message runs on it; Harness's own switch gives it the history and the session shows a line.
// What the session's engine cannot do is greyed with the reason by the code that already does it for the active one.
import { Check } from 'lucide-react'
import { useCallback } from 'react'
import { useT } from '@/i18n'
import { api } from '@/lib/api'
import { useEngines } from '@/lib/queries/engines'
import { useMut } from '@/lib/queries/util'
import type { Session } from '@/lib/types'
import { DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator } from '@/components/ui'

/** The engine a session (or a new session) runs on: `id` when it is known, else Harness's active engine. */
export function useSessionEngine(id?: string | null) {
  const { data } = useEngines()
  const want = id && data?.engines.some((e) => e.id === id) ? id : data?.active || data?.default || ''
  return { id: want, caps: data?.engines.find((e) => e.id === want) || null, active: data?.active || data?.default || '' }
}

export function useSetSessionEngine() {
  return useMut(({ id, engine }: { id: string; engine: string }) => api.put<Session>(`/api/sessions/${encodeURIComponent(id)}/engine`, { engine }), { invalidate: [['sessions']] })
}

/** The label of an engine id ("" when unknown). */
export function useEngineLabel() {
  const { data } = useEngines()
  return useCallback((id?: string | null) => data?.engines.find((e) => e.id === id)?.label || id || '', [data])
}

/** The "Engine" section of the model menu. `choice`: the session's own ("" = default); `inherited`: what Default runs. */
export function EngineSection({ choice, inherited, onEngine }: { choice: string; inherited?: string; onEngine: (id: string) => void }) {
  const t = useT()
  const { data } = useEngines()
  const label = useEngineLabel()
  const ready = (data?.engines || []).filter((e) => e.ready)
  const def = inherited || data?.active || ''
  const fromTopic = !!inherited && inherited !== data?.active
  return (
    <>
      <DropdownMenuLabel className="flex items-center justify-between text-xs font-normal text-muted-foreground" data-testid="hm-engine-section">
        <span className="font-medium text-foreground">{t('sessEngine.title')}</span>
        <span className="text-[10px]">{t('sessEngine.next')}</span>
      </DropdownMenuLabel>
      <DropdownMenuItem onSelect={() => choice && onEngine('')} data-testid="hm-engine-default">
        <span className="flex size-4 items-center justify-center">{!choice && <Check className="!text-foreground" />}</span>
        <span className="flex-1">{t('sessions.model.default')}</span>
        <span className="text-xs text-muted-foreground">
          {label(def)} · {fromTopic ? t('sessEngine.topic') : 'Harness'}
        </span>
      </DropdownMenuItem>
      {ready.map((e) => (
        <DropdownMenuItem key={e.id} onSelect={() => choice !== e.id && onEngine(e.id)} data-testid={`hm-engine-${e.id}`}>
          <span className="flex size-4 items-center justify-center">{choice === e.id && <Check className="!text-foreground" />}</span>
          <span className="min-w-0 flex-1 truncate">{e.label}</span>
          {e.status === 'beta' && <span className="shrink-0 text-[10px] text-muted-foreground">beta</span>}
        </DropdownMenuItem>
      ))}
      <div className="px-2 pb-1 text-[10px] text-muted-foreground">{t('sessEngine.more')}</div>
      <DropdownMenuSeparator />
    </>
  )
}
