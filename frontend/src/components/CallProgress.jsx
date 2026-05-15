import { useEffect, useState } from 'react'
import { LiveKitRoom, RoomAudioRenderer, StartAudio, useRoomContext } from '@livekit/components-react'

function TranscriptView() {
  const [lines, setLines] = useState([{ speaker: 'system', text: 'Connecting to agent...' }])
  const room = useRoomContext()

  useEffect(() => {
    const handler = (payload, participant) => {
      try {
        const text = new TextDecoder().decode(payload)
        setLines(prev => [...prev.filter(l => l.speaker !== 'system'), { speaker: participant?.identity || 'agent', text }])
      } catch (_) {}
    }
    room.on('dataReceived', handler)
    return () => room.off('dataReceived', handler)
  }, [room])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {lines.map((line, i) => (
        <div key={i} style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
          <div style={{
            width: 28, height: 28, borderRadius: '50%', flexShrink: 0,
            background: line.speaker === 'system' ? '#f1f3f4' : line.speaker === 'agent' ? 'var(--color-primary-light)' : 'var(--color-background)',
            border: '1px solid var(--color-border)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 10, color: 'var(--color-primary)', fontWeight: 600,
          }}>
            {line.speaker === 'agent' ? 'AI' : line.speaker === 'system' ? '⏳' : 'IVR'}
          </div>
          <div style={{
            background: line.speaker === 'agent' ? 'var(--color-background)' : '#fff',
            border: '1px solid var(--color-border)',
            borderRadius: '0 8px 8px 8px',
            padding: '8px 12px',
            fontSize: 13, lineHeight: 1.5, flex: 1,
            color: line.speaker === 'system' ? 'var(--color-text-hint)' : 'var(--color-text-primary)',
          }}>
            {line.text}
          </div>
        </div>
      ))}
    </div>
  )
}

export default function CallProgress({ roomToken, serverUrl }) {
  return (
    <LiveKitRoom
      token={roomToken}
      serverUrl={serverUrl || import.meta.env.VITE_LIVEKIT_URL || 'ws://localhost:7880'}
      connect={true}
      audio={false}
      video={false}
    >
      <RoomAudioRenderer />
      <StartAudio label="🔊 Click to enable audio" />
      <TranscriptView />
    </LiveKitRoom>
  )
}
