import React, {useState} from 'react'

export type Mark = {type: string; attrs?: {href?: string}}
export type InlineNode = {type: 'text'; text: string; marks?: Mark[]} | {type: 'hardBreak'}
export type Block = {type: string; attrs?: Record<string, any>; content?: any}
export type Evidence = {block_id: string; fragment_ids: string[]; status: string}
export type NoteWrapper = {
  schema_version: number
  theme_id: string
  title: string
  doc: {type: 'doc'; content: Block[]}
  evidence: Evidence[]
  locked_blocks: string[]
}
export type SourceOption = {id: string; name: string; revision: number; format?: string}

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

function randomId(blocks: Block[]) {
  const taken = new Set(blocks.map(b => b.attrs?.blockId as string))
  for (let attempt = 0; attempt < 20; attempt++) {
    let token = ''
    try {
      const bytes = new Uint8Array(4)
      crypto.getRandomValues(bytes)
      token = Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('')
    } catch {
      token = Math.random().toString(36).slice(2, 10)
    }
    const id = 'b-' + token
    if (!taken.has(id)) return id
  }
  return 'b-' + Date.now().toString(36)
}

export function plainText(nodes: any): string {
  if (!Array.isArray(nodes)) return ''
  return nodes.map(n => n?.type === 'hardBreak' ? '\n' : (n?.type === 'text' ? String(n.text ?? '') : '')).join('')
}

/** Formatting markers understood by the block editor: **bold**, *italic*, `code`. */
export function parseInline(text: string): InlineNode[] {
  const out: InlineNode[] = []
  let buffer = ''
  let index = 0
  const flush = () => {
    if (buffer) out.push({type: 'text', text: buffer})
    buffer = ''
  }
  while (index < text.length) {
    if (text[index] === '\n') {
      flush()
      out.push({type: 'hardBreak'})
      index += 1
      continue
    }
    if (text.startsWith('**', index)) {
      const end = text.indexOf('**', index + 2)
      if (end > index + 2) {
        flush()
        out.push({type: 'text', text: text.slice(index + 2, end), marks: [{type: 'bold'}]})
        index = end + 2
        continue
      }
    }
    if (text[index] === '`') {
      const end = text.indexOf('`', index + 1)
      if (end > index + 1) {
        flush()
        out.push({type: 'text', text: text.slice(index + 1, end), marks: [{type: 'code'}]})
        index = end + 1
        continue
      }
    }
    if (text[index] === '*' && text[index + 1] !== '*') {
      const end = text.indexOf('*', index + 1)
      if (end > index + 1) {
        flush()
        out.push({type: 'text', text: text.slice(index + 1, end), marks: [{type: 'italic'}]})
        index = end + 1
        continue
      }
    }
    buffer += text[index]
    index += 1
  }
  flush()
  return out
}

export function blockText(block: Block): string {
  switch (block.type) {
    case 'codeBlock':
      return Array.isArray(block.content) ? block.content.map((n: any) => n?.text ?? '').join('') : ''
    case 'paragraph':
    case 'heading':
    case 'unknown':
      return plainText(block.content)
    case 'bulletList':
    case 'orderedList':
      return (block.content || []).map((item: any) => (item.content || []).map((p: any) => plainText(p.content)).join('\n')).join('\n')
    case 'blockquote':
    case 'definition':
    case 'callout':
      return (block.content || []).map((p: any) => plainText(p.content)).join('\n')
    case 'formula':
      return String(block.attrs?.expression ?? '')
    case 'figure':
      return String(block.attrs?.caption ?? '')
    case 'reference':
      return String(block.attrs?.label ?? '')
    default:
      return ''
  }
}

const TYPE_LABELS: Record<string, string> = {
  paragraph: 'Абзац', heading: 'Заголовок', bulletList: 'Список', orderedList: 'Нумерованный список',
  blockquote: 'Цитата', codeBlock: 'Код', definition: 'Определение', callout: 'Пометка',
  formula: 'Формула', figure: 'Схема', reference: 'Переход к блоку', unknown: 'Заглушка импорта',
}

const TONES: {value: string; label: string}[] = [
  {value: 'source', label: 'Текст источника'},
  {value: 'inference', label: 'Вывод'},
  {value: 'review', label: 'Требует проверки'},
  {value: 'note', label: 'Заметка'},
]

export function emptyWrapper(title = 'Конспект'): NoteWrapper {
  return {
    schema_version: 1, theme_id: 'astrid-paper-v1', title,
    doc: {type: 'doc', content: []}, evidence: [], locked_blocks: [],
  }
}

export function starterFromText(text: string, title = 'Конспект', draft = false): NoteWrapper {
  const wrapper = emptyWrapper(title)
  const blocks: Block[] = []
  const paragraphs = text.split(/\n{2,}/).map(part => part.trim()).filter(Boolean)
  for (const paragraph of paragraphs) {
    blocks.push({type: 'paragraph', attrs: {blockId: randomId(blocks)}, content: parseInline(paragraph)})
  }
  if (!blocks.length) blocks.push({type: 'paragraph', attrs: {blockId: randomId(blocks)}, content: []})
  if (draft) {
    blocks.push({
      type: 'callout', attrs: {blockId: randomId(blocks), tone: 'review', label: 'Требует проверки'},
      content: [{type: 'paragraph', content: parseInline(
        'Черновик собран вручную из исходного текста. Проверьте формулировки по источнику и отметьте закреплённые блоки.',
      )}],
    })
  }
  wrapper.doc.content = blocks
  return wrapper
}

function makeBlock(type: string, blocks: Block[]): Block | null {
  const id = randomId(blocks)
  const attrs: Record<string, any> = {blockId: id}
  switch (type) {
    case 'paragraph':
      return {type, attrs, content: []}
    case 'heading':
      return {type, attrs: {...attrs, level: 2}, content: []}
    case 'bulletList':
    case 'orderedList':
      return {type, attrs, content: [{type: 'listItem', content: [{type: 'paragraph', content: []}]}]}
    case 'blockquote':
      return {type, attrs, content: [{type: 'paragraph', content: []}]}
    case 'codeBlock':
      return {type, attrs: {...attrs, language: ''}, content: [{type: 'text', text: ''}]}
    case 'definition':
      return {type, attrs: {...attrs, term: ''}, content: [{type: 'paragraph', content: []}]}
    case 'callout':
      return {type, attrs: {...attrs, tone: 'review', label: 'Требует проверки'},
        content: [{type: 'paragraph', content: []}]}
    case 'formula':
      return {type, attrs: {...attrs, expression: '', note: ''}}
    case 'figure':
      return {type, attrs: {...attrs, variant: 'scheme', caption: ''}}
    case 'reference': {
      const target = blocks.find(b => b.type !== 'reference')
      if (!target) return null
      return {type, attrs: {...attrs, target: target.attrs?.blockId ?? '', label: ''}}
    }
    default:
      return null
  }
}

function blockSummary(block: Block): string {
  const text = blockText(block).replace(/\s+/g, ' ').trim()
  const id = String(block.attrs?.blockId ?? '')
  const title = TYPE_LABELS[block.type] || block.type
  return `${id} · ${title}${text ? ' · ' + (text.length > 48 ? text.slice(0, 48) + '…' : text) : ' · пусто'}`
}

function setBlockText(block: Block, text: string): Block {
  switch (block.type) {
    case 'paragraph':
    case 'heading':
      return {...block, content: parseInline(text)}
    case 'codeBlock':
      return {...block, content: [{type: 'text', text}]}
    case 'bulletList':
    case 'orderedList':
      return {...block, content: text.split('\n').map(line => ({
        type: 'listItem', content: [{type: 'paragraph', content: parseInline(line)}],
      }))}
    case 'blockquote':
    case 'definition':
    case 'callout':
      return {...block, content: [{type: 'paragraph', content: parseInline(text)}]}
    default:
      return block
  }
}

type RowProps = {
  block: Block
  index: number
  total: number
  blocks: Block[]
  locked: boolean
  busy: boolean
  onChange: (block: Block) => void
  onMove: (index: number, delta: number) => void
  onRemove: () => void
  onToggleLock: () => void
}

function BlockRow({block, index, total, blocks, locked, busy, onChange, onMove, onRemove, onToggleLock}: RowProps) {
  const id = String(block.attrs?.blockId ?? '')
  const prefix = 'blk-' + id
  const text = blockText(block)
  const setAttr = (key: string, value: any) => onChange({...block, attrs: {...block.attrs, [key]: value}})
  const fields = () => {
    switch (block.type) {
      case 'paragraph':
        return <>
          <label htmlFor={prefix + '-text'}>Текст абзаца</label>
          <textarea id={prefix + '-text'} rows={3} disabled={busy || locked} value={text}
            onChange={e => onChange(setBlockText(block, e.target.value))}/>
        </>
      case 'heading':
        return <>
          <div className="note-row">
            <div>
              <label htmlFor={prefix + '-level'}>Уровень</label>
              <select id={prefix + '-level'} disabled={busy || locked} value={Number(block.attrs?.level ?? 2)}
                onChange={e => setAttr('level', Number(e.target.value))}>
                {[1, 2, 3, 4].map(level => <option key={level} value={level}>H{level}</option>)}
              </select>
            </div>
            <div className="fill">
              <label htmlFor={prefix + '-text'}>Текст заголовка</label>
              <input id={prefix + '-text'} type="text" disabled={busy || locked} value={text}
                onChange={e => onChange(setBlockText(block, e.target.value))}/>
            </div>
          </div>
        </>
      case 'bulletList':
      case 'orderedList':
        return <>
          <label htmlFor={prefix + '-text'}>{block.type === 'bulletList' ? 'Пункты списка' : 'Пункты нумерованного списка'} · по одному в строке</label>
          <textarea id={prefix + '-text'} rows={Math.min(10, Math.max(3, text.split('\n').length + 1))}
            disabled={busy || locked} value={text}
            onChange={e => onChange(setBlockText(block, e.target.value))}/>
        </>
      case 'blockquote':
        return <>
          <label htmlFor={prefix + '-text'}>Текст цитаты</label>
          <textarea id={prefix + '-text'} rows={3} disabled={busy || locked} value={text}
            onChange={e => onChange(setBlockText(block, e.target.value))}/>
        </>
      case 'codeBlock':
        return <>
          <div className="note-row">
            <div>
              <label htmlFor={prefix + '-lang'}>Язык (необязательно)</label>
              <input id={prefix + '-lang'} type="text" disabled={busy || locked} value={String(block.attrs?.language ?? '')}
                onChange={e => setAttr('language', e.target.value)}/>
            </div>
            <div className="fill">
              <label htmlFor={prefix + '-text'}>Текст кода · пробелы и переносы сохраняются</label>
              <textarea id={prefix + '-text'} rows={5} disabled={busy || locked} value={text}
                onChange={e => onChange(setBlockText(block, e.target.value))}/>
            </div>
          </div>
        </>
      case 'definition':
        return <>
          <label htmlFor={prefix + '-term'}>Термин · RU / LAT</label>
          <input id={prefix + '-term'} type="text" disabled={busy || locked} value={String(block.attrs?.term ?? '')}
            onChange={e => setAttr('term', e.target.value)}/>
          <label htmlFor={prefix + '-text'}>Определение</label>
          <textarea id={prefix + '-text'} rows={3} disabled={busy || locked} value={text}
            onChange={e => onChange(setBlockText(block, e.target.value))}/>
        </>
      case 'callout':
        return <>
          <div className="note-row">
            <div>
              <label htmlFor={prefix + '-tone'}>Вид пометки</label>
              <select id={prefix + '-tone'} disabled={busy || locked} value={String(block.attrs?.tone ?? 'note')}
                onChange={e => {
                  const tone = e.target.value
                  const label = TONES.find(t => t.value === tone)?.label ?? 'Заметка'
                  onChange({...block, attrs: {...block.attrs, tone, label}})
                }}>
                {TONES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
              </select>
            </div>
            <div className="fill">
              <label htmlFor={prefix + '-label'}>Видимая подпись</label>
              <input id={prefix + '-label'} type="text" disabled={busy || locked} value={String(block.attrs?.label ?? '')}
                onChange={e => setAttr('label', e.target.value)}/>
            </div>
          </div>
          <label htmlFor={prefix + '-text'}>Текст пометки</label>
          <textarea id={prefix + '-text'} rows={3} disabled={busy || locked} value={text}
            onChange={e => onChange(setBlockText(block, e.target.value))}/>
        </>
      case 'formula':
        return <>
          <label htmlFor={prefix + '-expr'}>Формула · \frac{'{a}{b}'}, \sqrt{'{x}'}, x^2, x_1, \alpha, \text{'{…}'}</label>
          <input id={prefix + '-expr'} className="mono-input" type="text" disabled={busy || locked}
            value={String(block.attrs?.expression ?? '')} placeholder="\frac{a^2}{\sqrt{b}} = \alpha"
            onChange={e => setAttr('expression', e.target.value)}/>
          <label htmlFor={prefix + '-note'}>Пояснение к формуле (необязательно)</label>
          <input id={prefix + '-note'} type="text" disabled={busy || locked} value={String(block.attrs?.note ?? '')}
            onChange={e => setAttr('note', e.target.value)}/>
        </>
      case 'figure':
        return <>
          <div className="note-row">
            <div>
              <label htmlFor={prefix + '-variant'}>Демонстрационная схема</label>
              <select id={prefix + '-variant'} disabled={busy || locked}
                value={String(block.attrs?.variant ?? 'scheme')}
                onChange={e => setAttr('variant', e.target.value)}>
                <option value="scheme">Три области</option>
                <option value="compare">Сравнение столбцов</option>
              </select>
            </div>
            <div className="fill">
              <label htmlFor={prefix + '-caption'}>Подпись к рисунку</label>
              <input id={prefix + '-caption'} type="text" disabled={busy || locked}
                value={String(block.attrs?.caption ?? '')} placeholder="Демонстрационная геометрия"
                onChange={e => setAttr('caption', e.target.value)}/>
            </div>
          </div>
        </>
      case 'reference':
        return <>
          <div className="note-row">
            <div>
              <label htmlFor={prefix + '-target'}>Блок назначения</label>
              <select id={prefix + '-target'} disabled={busy || locked} value={String(block.attrs?.target ?? '')}
                onChange={e => setAttr('target', e.target.value)}>
                {blocks.filter((_, i) => i !== index).map(other => (
                  <option key={other.attrs?.blockId} value={other.attrs?.blockId}>{blockSummary(other)}</option>
                ))}
              </select>
            </div>
            <div className="fill">
              <label htmlFor={prefix + '-label'}>Текст перехода</label>
              <input id={prefix + '-label'} type="text" disabled={busy || locked}
                value={String(block.attrs?.label ?? '')} placeholder="К разделу о строении"
                onChange={e => setAttr('label', e.target.value)}/>
            </div>
          </div>
        </>
      case 'unknown':
        return <>
          <small className="hint">Блок сохранён из импорта HTML как данные. Содержимое не исполняется и не редактируется.</small>
          <p className="block-readonly">{text || 'Нет текста'}</p>
          {block.attrs?.detail && <p className="block-detail">{String(block.attrs.detail)}</p>}
        </>
      default:
        return <p className="block-readonly">Неизвестный тип блока. Данные сохраняются как есть.</p>
    }
  }
  return <section className="note-block">
    <div className="note-block-head">
      <small>{index+1} · {TYPE_LABELS[block.type] || block.type}{locked ? ' · закреплён' : ''}</small>
      <div className="note-block-actions">
        <label className="lock"><input type="checkbox" checked={locked} disabled={busy}
          onChange={onToggleLock}/>Закрепить</label>
        <button type="button" className="icon" disabled={busy || locked || index === 0} aria-label="Поднять блок"
          title="Поднять блок" onClick={() => onMove(index, -1)}>↑</button>
        <button type="button" className="icon" disabled={busy || locked || index === total - 1}
          aria-label="Опустить блок" title="Опустить блок" onClick={() => onMove(index, 1)}>↓</button>
        <button type="button" disabled={busy || locked} aria-label="Удалить блок" title="Удалить блок"
          onClick={onRemove}>Удалить</button>
      </div>
    </div>
    {fields()}
  </section>
}

type EditorProps = {
  initial: NoteWrapper
  base: string
  sources: SourceOption[]
  initialSource: string
  busy: boolean
  onSave: (wrapper: NoteWrapper, source: string) => void
  onCancel: () => void
}

const ADDABLE = ['paragraph', 'heading', 'bulletList', 'orderedList', 'blockquote', 'codeBlock',
  'definition', 'callout', 'formula', 'figure', 'reference']

export function NoteEditor({initial, sources, initialSource, busy, onSave, onCancel}: EditorProps) {
  const [wrapper, setWrapper] = useState<NoteWrapper>(() => clone(initial))
  const [source, setSource] = useState(initialSource)
  const [error, setError] = useState('')
  const blocks = wrapper.doc.content
  const lockedIds = wrapper.locked_blocks || []

  const update = (mutator: (next: NoteWrapper) => void) => {
    setWrapper(prev => {
      const next = clone(prev)
      next.evidence = next.evidence || []
      next.locked_blocks = next.locked_blocks || []
      mutator(next)
      return next
    })
  }

  const add = (type: string) => update(next => {
    const created = makeBlock(type, next.doc.content)
    if (created) next.doc.content.push(created)
  })

  const submit = () => {
    setError('')
    if (!wrapper.title.trim()) {
      setError('Укажите название конспекта.')
      return
    }
    if (!wrapper.doc.content.length) {
      setError('Добавьте хотя бы один блок конспекта.')
      return
    }
    for (const block of wrapper.doc.content) {
      const id = String(block.attrs?.blockId ?? '')
      if (block.type === 'formula' && !String(block.attrs?.expression ?? '').trim()) {
        setError(`Заполните формулу в блоке ${id}.`)
        return
      }
      if (block.type === 'reference') {
        if (!block.attrs?.target) {
          setError(`Выберите блок назначения для ссылки ${id}.`)
          return
        }
        if (!String(block.attrs?.label ?? '').trim()) {
          setError(`Введите текст перехода для блока ${id}.`)
          return
        }
      }
    }
    onSave(wrapper, source)
  }

  return <div className="note-editor">
    <div className="note-meta">
      <div>
        <label htmlFor="note-title">Название конспекта</label>
        <input id="note-title" type="text" maxLength={200} disabled={busy} value={wrapper.title}
          onChange={e => update(next => { next.title = e.target.value })}/>
      </div>
      <div>
        <label htmlFor="note-source">Основание</label>
        <select id="note-source" disabled={busy} value={source} onChange={e => setSource(e.target.value)}>
          <option value="">Без источника</option>
          {sources.map(item => <option key={item.id} value={item.id}>{item.name} · ред. {item.revision}</option>)}
        </select>
      </div>
    </div>
    <details className="info note-help"><summary>Подсказка по разметке</summary>
      <p>В абзацах, заголовках и пометках работают маркеры **жирный**, *курсив*, `код`. Перенос строки сохраняется. Закреплённый блок защищён от правки до снятия отметки.</p>
    </details>
    <div className="block-builder" role="group" aria-label="Добавить блок">
      {ADDABLE.slice(0,2).map(type=><button type="button" key={type} disabled={busy}
        onClick={()=>add(type)}>+ {TYPE_LABELS[type]}</button>)}
      <select aria-label="Добавить другой блок" disabled={busy} value="" onChange={event=>{
        if(event.currentTarget.value)add(event.currentTarget.value)
      }}>
        <option value="" disabled>Другие блоки…</option>
        {ADDABLE.slice(2).map(type=><option key={type} value={type}
          disabled={type==='reference'&&!blocks.some(b=>b.type!=='reference')}>{TYPE_LABELS[type]}</option>)}
      </select>
    </div>
    {blocks.length === 0 && <p className="empty small-empty">В конспекте пока нет блоков. Добавьте абзац или заголовок.</p>}
    {blocks.map((block, index) => {
      const id = String(block.attrs?.blockId ?? '')
      return <BlockRow key={id} block={block} index={index} total={blocks.length} blocks={blocks}
        locked={lockedIds.includes(id)} busy={busy}
        onChange={updated => update(next => { next.doc.content[index] = updated })}
        onMove={(from, delta) => update(next => {
          const to = from + delta
          if (to < 0 || to >= next.doc.content.length) return
          const list = next.doc.content
          ;[list[from], list[to]] = [list[to], list[from]]
        })}
        onRemove={() => update(next => {
          // Удаляем ссылки на блок вместе с его привязками. Нумерация на экране не заменяет blockId.
          next.doc.content = next.doc.content.filter((_, i) => i !== index)
            .filter(b => !(b.type === 'reference' && b.attrs?.target === id))
          next.evidence = next.evidence.filter(e => e.block_id !== id)
          next.locked_blocks = next.locked_blocks.filter(x => x !== id)
        })}
        onToggleLock={() => update(next => {
          next.locked_blocks = next.locked_blocks.includes(id)
            ? next.locked_blocks.filter(x => x !== id)
            : [...next.locked_blocks, id]
        })}
      />
    })}
    {error && <div role="alert" className="note-error">{error}</div>}
    <div className="tools note-savebar">
      <button type="button" className="primary" disabled={busy} onClick={submit}>Сохранить новую редакцию</button>
      <button type="button" disabled={busy} onClick={onCancel}>Отмена</button>
    </div>
  </div>
}

export function NotePaper({html}: {html: string}) {
  return <article className="paper note-paper" dangerouslySetInnerHTML={{__html: html}}/>
}
