import React, {useEffect, useRef, useState} from 'react'
import {EditorContent, NodeViewContent, NodeViewWrapper, ReactNodeViewRenderer, useEditor, useEditorState} from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import Image from '@tiptap/extension-image'
import {Table, TableCell, TableHeader, TableRow} from '@tiptap/extension-table'
import TextAlign from '@tiptap/extension-text-align'
import {Extension, Node, mergeAttributes} from '@tiptap/core'
import type {JSONContent, NodeViewProps} from '@tiptap/core'
import type {NoteWrapper, SourceOption} from './notes'
import {readNoteDraft,writeNoteDraft,removeNoteDraft,exportNoteDraft,type Draft} from './note-draft'

const TONES = [['source', 'Текст источника'], ['inference', 'Вывод'], ['review', 'Требует проверки'], ['note', 'Заметка']]
const BLOCK_NAMES: Record<string, string> = {
  paragraph: 'Абзац', heading: 'Заголовок', bulletList: 'Список', orderedList: 'Нумерованный список',
  blockquote: 'Цитата', codeBlock: 'Код', table: 'Таблица', definition: 'Определение', callout: 'Пометка',
  formula: 'Формула', figure: 'Схема', reference: 'Переход', image: 'Изображение', unknown: 'Заглушка',
}

function newBlockId() {
  const bytes = new Uint8Array(4)
  try { crypto.getRandomValues(bytes) } catch { return 'b-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6) }
  return 'b-' + Array.from(bytes, b => b.toString(16).padStart(2, '0')).join('')
}

function blockLabel(node: JSONContent) {
  const text = collectText(node).replace(/\s+/g, ' ').trim()
  return text ? (text.length > 38 ? text.slice(0, 38) + '…' : text) : (BLOCK_NAMES[String(node.type)] || 'Блок')
}

function collectText(node: any): string {
  if (!node) return ''
  if (node.type === 'text') return String(node.text || '')
  if (Array.isArray(node.content)) return node.content.map(collectText).join(' ')
  return String(node.attrs?.term || node.attrs?.caption || node.attrs?.label || node.attrs?.expression || node.attrs?.alt || '')
}

function DefinitionView({node, updateAttributes, editor}: NodeViewProps) {
  return <NodeViewWrapper className="rt-block rt-definition">
    <div className="rt-block-label">Определение</div>
    <input className="rt-attr-input rt-term" value={String(node.attrs.term || '')} placeholder="Термин или словосочетание"
      disabled={!editor.isEditable} onChange={e => updateAttributes({term: e.target.value})}/>
    <NodeViewContent className="rt-block-content"/>
  </NodeViewWrapper>
}

function CalloutView({node, updateAttributes, editor}: NodeViewProps) {
  return <NodeViewWrapper className="rt-block rt-callout">
    <div className="rt-block-row">
      <select className="rt-attr-input" value={String(node.attrs.tone || 'note')} disabled={!editor.isEditable}
        onChange={e => {
          const label = TONES.find(([value]) => value === e.target.value)?.[1] || 'Заметка'
          updateAttributes({tone: e.target.value, label})
        }}>
        {TONES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select>
      <input className="rt-attr-input" value={String(node.attrs.label || '')} placeholder="Видимая подпись"
        disabled={!editor.isEditable} onChange={e => updateAttributes({label: e.target.value})}/>
    </div>
    <NodeViewContent className="rt-block-content"/>
  </NodeViewWrapper>
}

function FormulaView({node, updateAttributes, editor}: NodeViewProps) {
  return <NodeViewWrapper className="rt-block rt-formula" data-drag-handle>
    <div className="rt-block-label">Формула · LaTeX-подмножество</div>
    <input className="rt-attr-input" value={String(node.attrs.expression || '')} placeholder="\frac{a}{b} = \alpha"
      aria-label="Формула" disabled={!editor.isEditable} onChange={e => updateAttributes({expression: e.target.value})}/>
    <input className="rt-attr-input" value={String(node.attrs.note || '')} placeholder="Пояснение к формуле (необязательно)"
      aria-label="Пояснение к формуле" disabled={!editor.isEditable} onChange={e => updateAttributes({note: e.target.value})}/>
  </NodeViewWrapper>
}

function FigureView({node, updateAttributes, editor}: NodeViewProps) {
  return <NodeViewWrapper className="rt-block rt-figure" data-drag-handle>
    <div className="rt-block-label">Схема · SVG встраивается в экспорт</div>
    <div className="rt-block-row">
      <select className="rt-attr-input" value={String(node.attrs.variant || 'scheme')} disabled={!editor.isEditable}
        onChange={e => updateAttributes({variant: e.target.value})}>
        <option value="scheme">Три области</option>
        <option value="compare">Сравнение столбцов</option>
      </select>
      <input className="rt-attr-input" value={String(node.attrs.caption || '')} placeholder="Подпись к схеме"
        disabled={!editor.isEditable} onChange={e => updateAttributes({caption: e.target.value})}/>
    </div>
  </NodeViewWrapper>
}

function ReferenceView({node, updateAttributes, editor}: NodeViewProps) {
  const targets: {id: string, label: string}[] = []
  editor.state.doc.forEach(child => {
    const id = child.attrs?.blockId
    if (typeof id === 'string' && id && id !== node.attrs.blockId) targets.push({id, label: blockLabel(child.toJSON())})
  })
  const current = String(node.attrs.target || '')
  if (current && !targets.some(item => item.id === current)) targets.push({id: current, label: 'Текущий блок назначения'})
  return <NodeViewWrapper className="rt-block rt-reference" data-drag-handle>
    <div className="rt-block-row">
      <select className="rt-attr-input" aria-label="Блок назначения" value={current} disabled={!editor.isEditable}
        onChange={e => updateAttributes({target: e.target.value})}>
        {!targets.length && <option value="">Нет блоков для перехода</option>}
        {targets.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
      </select>
      <input className="rt-attr-input" value={String(node.attrs.label || '')} placeholder="Текст перехода"
        disabled={!editor.isEditable} onChange={e => updateAttributes({label: e.target.value})}/>
    </div>
  </NodeViewWrapper>
}

function UnknownView({node, editor}: NodeViewProps) {
  return <NodeViewWrapper className="rt-block rt-unknown">
    <div className="rt-block-label">Неизвестный блок · &lt;{String(node.attrs.originalTag || 'unknown')}&gt;</div>
    <NodeViewContent className="rt-block-content"/>
    <small className="rt-small">{String(node.attrs.detail || 'Сохранён как данные без оформления.')}</small>
    {!editor.isEditable && <small className="rt-small">Только чтение</small>}
  </NodeViewWrapper>
}

const Definition = Node.create({
  name: 'definition', group: 'block', content: 'paragraph+', defining: true,
  addAttributes() { return {term: {default: ''}} },
  parseHTML() { return [{tag: 'section.rt-definition'}] },
  renderHTML({HTMLAttributes}) { return ['section', mergeAttributes(HTMLAttributes, {class: 'rt-definition'}), 0] },
  addNodeView() { return ReactNodeViewRenderer(DefinitionView) },
})

const Callout = Node.create({
  name: 'callout', group: 'block', content: 'paragraph+',
  addAttributes() { return {tone: {default: 'note'}, label: {default: 'Заметка'}} },
  parseHTML() { return [{tag: 'aside.rt-callout'}] },
  renderHTML({HTMLAttributes}) { return ['aside', mergeAttributes(HTMLAttributes, {class: 'rt-callout'}), 0] },
  addNodeView() { return ReactNodeViewRenderer(CalloutView) },
})

const Formula = Node.create({
  name: 'formula', group: 'block', atom: true, selectable: true, draggable: true,
  addAttributes() { return {expression: {default: ''}, note: {default: ''}} },
  parseHTML() { return [{tag: 'div.rt-formula'}] },
  renderHTML({HTMLAttributes}) { return ['div', mergeAttributes(HTMLAttributes, {class: 'rt-formula'})] },
  addNodeView() { return ReactNodeViewRenderer(FormulaView) },
})

const Figure = Node.create({
  name: 'figure', group: 'block', atom: true, selectable: true, draggable: true,
  addAttributes() { return {variant: {default: 'scheme'}, caption: {default: ''}} },
  parseHTML() { return [{tag: 'figure.rt-figure'}] },
  renderHTML({HTMLAttributes}) { return ['figure', mergeAttributes(HTMLAttributes, {class: 'rt-figure'})] },
  addNodeView() { return ReactNodeViewRenderer(FigureView) },
})

const Reference = Node.create({
  name: 'reference', group: 'block', atom: true, selectable: true, draggable: true,
  addAttributes() { return {target: {default: ''}, label: {default: ''}} },
  parseHTML() { return [{tag: 'p.rt-reference'}] },
  renderHTML({HTMLAttributes}) { return ['p', mergeAttributes(HTMLAttributes, {class: 'rt-reference'})] },
  addNodeView() { return ReactNodeViewRenderer(ReferenceView) },
})

const Unknown = Node.create({
  name: 'unknown', group: 'block', content: 'inline*',
  addAttributes() { return {originalTag: {default: 'unknown'}, detail: {default: ''}} },
  parseHTML() { return [{tag: 'aside.rt-unknown'}] },
  renderHTML({HTMLAttributes}) { return ['aside', mergeAttributes(HTMLAttributes, {class: 'rt-unknown'}), 0] },
  addNodeView() { return ReactNodeViewRenderer(UnknownView) },
})

const BlockId = Extension.create({
  name: 'astridBlockId',
  addGlobalAttributes() {
    return [{
      types: ['paragraph', 'heading', 'bulletList', 'orderedList', 'blockquote', 'codeBlock',
        'horizontalRule', 'image', 'table', 'definition', 'callout', 'formula', 'figure', 'reference', 'unknown'],
      attributes: {
        blockId: {
          default: null,
          parseHTML: element => element.getAttribute('data-block-id'),
          renderHTML: attributes => attributes.blockId ? {'data-block-id': attributes.blockId} : {},
        },
      },
    }]
  },
})

function normalizeDocument(doc: JSONContent, initial: NoteWrapper) {
  const content = Array.isArray(doc.content) ? doc.content : []
  const used = new Set<string>()
  const nodes = content.map(node => {
    let id = node.attrs?.blockId
    if (typeof id !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(id) || used.has(id)) id = newBlockId()
    used.add(id)
    return {...node, attrs: {...(node.attrs || {}), blockId: id}}
  })
  if (!nodes.length) {
    const id = newBlockId(); used.add(id)
    nodes.push({type: 'paragraph', attrs: {blockId: id}, content: []})
  }
  return {
    doc: {type: 'doc', content: nodes} as NoteWrapper['doc'],
    evidence: (initial.evidence || []).filter(item => used.has(item.block_id)),
    locked_blocks: (initial.locked_blocks || []).filter(id => used.has(id)),
  }
}

type Props = {
  initial: NoteWrapper
  base: string
  draftKey: string
  draftOrigin: string
  sources: SourceOption[]
  initialSource: string
  busy: boolean
  onSave: (wrapper: NoteWrapper, source: string) => Promise<boolean>
  onCancel: () => void
}

export function NoteEditor({initial, base, draftKey, draftOrigin, sources, initialSource, busy, onSave, onCancel}: Props) {
  const [title, setTitle] = useState(initial.title || 'Конспект')
  const [source, setSource] = useState(initialSource)
  const [editorError, setEditorError] = useState('')
  const [linkOpen, setLinkOpen] = useState(false)
  const [linkUrl, setLinkUrl] = useState('')
  const imageInput = useRef<HTMLInputElement>(null)
  const [recovery,setRecovery]=useState<{draft:Draft|null,error:string}>(()=>{try{return {draft:readNoteDraft(draftKey),error:''}}catch(e){return {draft:null,error:String(e)}}})
  const [draftStatus,setDraftStatus]=useState('Черновик хранится локально и не публикуется до сохранения редакции.')
  const [writer]=useState(()=>crypto.randomUUID())
  const stateRef=useRef({title,source,recovery});stateRef.current={title,source,recovery}
  const pending=!!recovery.draft
  const blocked=busy||pending


  const editor = useEditor({
    immediatelyRender: false,
    extensions: [
      StarterKit.configure({
        heading: {levels: [1, 2, 3, 4]},
        link: {openOnClick: false, autolink: true, linkOnPaste: true},
      }),
      Image.configure({inline: false, allowBase64: true}),
      Table.configure({resizable: false}),
      TableRow, TableHeader, TableCell,
      TextAlign.configure({types: ['heading', 'paragraph']}),
      Definition, Callout, Formula, Figure, Reference, Unknown, BlockId,
    ],
    content: JSON.parse(JSON.stringify(initial.doc)),
    editorProps: {
      attributes: {class: 'rich-editor-content', spellcheck: 'true', 'aria-label': 'Текст конспекта'},
    },
  })

  function snapshot(t:string,src:string):Draft|null{
    if(!editor)return null
    return {version:1,writer,base,origin:draftOrigin,initialSource,source:src,updated:Date.now(),wrapper:{...initial,title:t,doc:editor.getJSON() as NoteWrapper['doc']}}
  }
  function remember(t:string,src:string,prior?:string){
    const d=snapshot(t,src);if(!d||(!prior&&stateRef.current.recovery.draft))return
    try{writeNoteDraft(draftKey,d,prior);setDraftStatus('Локальный черновик сохранён · '+new Date(d.updated).toLocaleTimeString('ru-RU'))}catch(e){setDraftStatus(String(e))}
  }
  useEffect(()=>{if(!editor)return;const changed=()=>remember(stateRef.current.title,stateRef.current.source);editor.on('update',changed);return()=>{editor.off('update',changed)}},[editor,draftKey,base,draftOrigin,writer])
  useEffect(()=>{editor?.setEditable(!blocked)},[editor,blocked])
  const compatible=!!recovery.draft&&recovery.draft.base===base&&recovery.draft.origin===draftOrigin&&recovery.draft.initialSource===initialSource&&(!recovery.draft.source||sources.some(s=>s.id===recovery.draft?.source))
  function restore(){const d=recovery.draft;if(!editor||!d||!compatible)return
    editor.commands.setContent(d.wrapper.doc,{emitUpdate:false});setTitle(d.wrapper.title);setSource(d.source);stateRef.current={title:d.wrapper.title,source:d.source,recovery:{draft:null,error:''}};setRecovery({draft:null,error:''});remember(d.wrapper.title,d.source,d.writer)
  }
  function discard(){const d=recovery.draft;if(!d||!confirm('Удалить сохранённый локальный черновик? Другие редакции не затрагиваются.'))return
    try{removeNoteDraft(draftKey,d.writer);setRecovery({draft:readNoteDraft(draftKey),error:''});setDraftStatus('Локальный черновик удалён.')}catch(e){setDraftStatus(String(e))}
  }
  const fallback = {
    bold: false, italic: false, underline: false, strike: false, code: false,
    blockstyle: 'paragraph', bulletList: false, orderedList: false, blockquote: false, codeBlock: false,
    align: 'left', canUndo: false, canRedo: false, table: false, link: false,
  }
  const state = useEditorState({
    editor,
    selector: ({editor}) => {
      if (!editor) return fallback
      const heading = [1, 2, 3, 4].find(level => editor.isActive('heading', {level})) || 0
      const blockstyle = heading ? 'h' + heading : editor.isActive('blockquote') ? 'blockquote'
        : editor.isActive('codeBlock') ? 'codeBlock' : 'paragraph'
      const align = editor.getAttributes('heading').textAlign || editor.getAttributes('paragraph').textAlign || 'left'
      return {
        bold: editor.isActive('bold'), italic: editor.isActive('italic'), underline: editor.isActive('underline'),
        strike: editor.isActive('strike'), code: editor.isActive('code'), blockstyle,
        bulletList: editor.isActive('bulletList'), orderedList: editor.isActive('orderedList'),
        blockquote: editor.isActive('blockquote'), codeBlock: editor.isActive('codeBlock'),
        align: ['left', 'center', 'right', 'justify'].includes(align) ? align : 'left',
        canUndo: editor.can().undo(), canRedo: editor.can().redo(), table: editor.isActive('table'),
        link: editor.isActive('link'),
      }
    },
  }) || fallback

  function setLink() {
    if (!editor) return
    let value = linkUrl.trim()
    if (!value) {
      editor.chain().focus().extendMarkRange('link').unsetLink().run()
      setLinkOpen(false); return
    }
    if (!value.startsWith('#') && !/^https?:\/\//i.test(value) && !/^mailto:/i.test(value)) value = 'https://' + value
    editor.chain().focus().extendMarkRange('link').setLink({href: value}).run()
    setLinkOpen(false); setLinkUrl('')
  }

  function openLink() {
    if (!editor) return
    setLinkUrl(String(editor.getAttributes('link').href || ''))
    setLinkOpen(!linkOpen)
  }

  function insertSpecial(value: string) {
    if (!editor || !value) return
    setEditorError('')
    if (value === 'definition') {
      editor.chain().focus().insertContent({type: 'definition', attrs: {blockId: newBlockId(), term: ''},
        content: [{type: 'paragraph'}]}).run()
    } else if (value === 'callout') {
      editor.chain().focus().insertContent({type: 'callout', attrs: {blockId: newBlockId(), tone: 'review', label: 'Требует проверки'},
        content: [{type: 'paragraph'}]}).run()
    } else if (value === 'formula') {
      editor.chain().focus().insertContent({type: 'formula', attrs: {blockId: newBlockId(),
        expression: 'a^2 + b^2 = c^2', note: ''}}).run()
    } else if (value === 'figure') {
      editor.chain().focus().insertContent({type: 'figure', attrs: {blockId: newBlockId(),
        variant: 'scheme', caption: 'Учебная схема'}}).run()
    } else if (value === 'reference') {
      const ids: string[] = []
      editor.state.doc.forEach(child => { if (typeof child.attrs?.blockId === 'string') ids.push(child.attrs.blockId) })
      const id = newBlockId()
      const target = ids.find(item => item !== id)
      if (!target) { setEditorError('Добавьте блок перед переходом.'); return }
      editor.chain().focus().insertContent({type: 'reference', attrs: {blockId: id, target, label: 'Перейти к блоку'}}).run()
    }
  }

  async function insertImage(file?: File) {
    if (!file || !editor) return
    setEditorError('')
    if (!/^image\/(png|jpeg|webp|gif)$/i.test(file.type)) { setEditorError('Выберите PNG, JPEG, WebP или GIF.'); return }
    if (file.size > 150 * 1024) { setEditorError('Изображение должно быть не больше 150 КиБ: оно встраивается в конспект целиком.'); return }
    const data = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader()
      reader.onerror = () => reject(new Error('Не удалось прочитать изображение.'))
      reader.onload = () => resolve(String(reader.result))
      reader.readAsDataURL(file)
    }).catch(error => { setEditorError(String(error)); return '' })
    if (data) editor.chain().focus().setImage({src: data, alt: file.name, title: ''}).run()
  }

  async function save() {
    if (!editor || blocked) return
    setEditorError('')
    if (!title.trim()) { setEditorError('Укажите название конспекта.'); return }
    const normalized = normalizeDocument(editor.getJSON(), initial)
    remember(title,source)
    const ok=await onSave({...initial, title: title.trim(), doc: normalized.doc, evidence: normalized.evidence,
      locked_blocks: normalized.locked_blocks}, source)
    if(ok)try{removeNoteDraft(draftKey,writer)}catch{/* a concurrent/newer draft remains */}
  }

  return <div className="rt-shell">
    {recovery.draft&&<section className="wsNotice" role="status"><strong>Незавершённый локальный черновик</strong><p>{recovery.draft.wrapper.title||'Без названия'} · {new Date(recovery.draft.updated).toLocaleString('ru-RU')}</p><p>{compatible?'Основание и редакция совпадают. Восстановление не публикует текст.':'Основание, источник или редакция изменились. Автоматически заменять актуальную версию нельзя.'}</p><div className="tools"><button type="button" disabled={!compatible||!editor} onClick={restore}>Восстановить черновик</button><button type="button" onClick={()=>exportNoteDraft(recovery.draft!)}>Скачать сохранённый черновик</button><button type="button" onClick={discard}>Удалить локальный черновик</button></div></section>}
    {recovery.error&&<p role="alert">{recovery.error}</p>}
    <div className="rt-meta">
      <label htmlFor="note-title">Название<input id="note-title" type="text" maxLength={200} value={title}
        disabled={blocked} onChange={e => {setTitle(e.target.value);remember(e.target.value,source)}}/></label>
      <label htmlFor="note-source">Основание
        <select id="note-source" value={source} disabled={blocked} onChange={e => {setSource(e.target.value);remember(title,e.target.value)}}>
          <option value="">Без источника</option>
          {sources.map(item => <option key={item.id} value={item.id}>{item.name} · ред. {item.revision}</option>)}
        </select>
      </label>
    </div>
    {editor && <div className="rt-toolbar" role="toolbar" aria-label="Форматирование конспекта">
      <button type="button" className="rt-tool" aria-label="Отменить" title="Отменить (Ctrl+Z)" disabled={blocked || !state.canUndo}
        onClick={() => editor.chain().focus().undo().run()}>↶</button>
      <button type="button" className="rt-tool" aria-label="Повторить" title="Повторить (Ctrl+Y)" disabled={blocked || !state.canRedo}
        onClick={() => editor.chain().focus().redo().run()}>↷</button>
      <span className="rt-divider"/>
      <select className="rt-select" aria-label="Стиль абзаца" value={state.blockstyle} disabled={blocked}
        onChange={e => {
          const value = e.target.value
          if (value === 'paragraph') editor.chain().focus().setParagraph().run()
          else if (value.startsWith('h')) editor.chain().focus().toggleHeading({level: Number(value.slice(1)) as 1 | 2 | 3 | 4}).run()
          else if (value === 'blockquote') editor.chain().focus().toggleBlockquote().run()
          else if (value === 'codeBlock') editor.chain().focus().toggleCodeBlock().run()
        }}>
        <option value="paragraph">Обычный текст</option>
        <option value="h1">Заголовок 1</option>
        <option value="h2">Заголовок 2</option>
        <option value="h3">Заголовок 3</option>
        <option value="h4">Заголовок 4</option>
        <option value="blockquote">Цитата</option>
        <option value="codeBlock">Код</option>
      </select>
      <span className="rt-divider"/>
      {([
        ['bold', 'B', 'Полужирный (Ctrl+B)'], ['italic', 'I', 'Курсив (Ctrl+I)'], ['underline', 'U', 'Подчёркнутый (Ctrl+U)'],
        ['strike', 'S', 'Зачёркнутый'], ['code', '<>', 'Моноширинный'],
      ] as const).map(([name, glyph, label]) => <button key={name} type="button" className="rt-tool rt-glyph"
        aria-label={label} title={label} aria-pressed={state[name]} disabled={blocked}
        onClick={() => {
          const chain = editor.chain().focus()
          if (name === 'bold') chain.toggleBold().run()
          else if (name === 'italic') chain.toggleItalic().run()
          else if (name === 'underline') chain.toggleUnderline().run()
          else if (name === 'strike') chain.toggleStrike().run()
          else chain.toggleCode().run()
        }}>{glyph}</button>)}
      <span className="rt-divider"/>
      {([
        ['left', 'Слева', 'Выровнять по левому краю'], ['center', 'Центр', 'Выровнять по центру'],
        ['right', 'Справа', 'Выровнять по правому краю'], ['justify', 'Ширина', 'Выровнять по ширине'],
      ] as const).map(([value, glyph, label]) => <button key={value} type="button" className="rt-tool"
        aria-label={label} title={label} aria-pressed={state.align === value} disabled={blocked}
        onClick={() => editor.chain().focus().setTextAlign(value).run()}>{glyph}</button>)}
      <span className="rt-divider"/>
      <button type="button" className="rt-tool" aria-label="Маркированный список" title="Маркированный список"
        aria-pressed={state.bulletList} disabled={blocked} onClick={() => editor.chain().focus().toggleBulletList().run()}>• Список</button>
      <button type="button" className="rt-tool" aria-label="Нумерованный список" title="Нумерованный список"
        aria-pressed={state.orderedList} disabled={blocked} onClick={() => editor.chain().focus().toggleOrderedList().run()}>1. Список</button>
      <button type="button" className="rt-tool" aria-label="Блок ссылок" title="Блок ссылок"
        aria-pressed={state.blockquote} disabled={blocked} onClick={() => editor.chain().focus().toggleBlockquote().run()}>Цитата</button>
      <button type="button" className="rt-tool" aria-label="Блок кода" title="Блок кода"
        aria-pressed={state.codeBlock} disabled={blocked} onClick={() => editor.chain().focus().toggleCodeBlock().run()}>Код</button>
      <span className="rt-divider"/>
      <button type="button" className="rt-tool" aria-label="Вставить ссылку" title="Вставить или изменить ссылку"
        aria-pressed={linkOpen || state.link} disabled={blocked} onClick={openLink}>Ссылка</button>
      <button type="button" className="rt-tool" aria-label="Вставить изображение" title="Вставить изображение до 150 КиБ"
        disabled={blocked} onClick={() => imageInput.current?.click()}>Изображение</button>
      <input ref={imageInput} type="file" hidden accept="image/png,image/jpeg,image/webp,image/gif"
        onChange={e => { const file = e.target.files?.[0]; e.target.value = ''; void insertImage(file) }}/>
      <button type="button" className="rt-tool" aria-label="Вставить таблицу" title="Вставить таблицу 3×3"
        disabled={blocked} onClick={() => editor.chain().focus().insertTable({rows: 3, cols: 3, withHeaderRow: true}).run()}>Таблица</button>
      {state.table && <>
        <button type="button" className="rt-tool" aria-label="Добавить строку" title="Добавить строку ниже"
          disabled={blocked} onClick={() => editor.chain().focus().addRowAfter().run()}>+ строка</button>
        <button type="button" className="rt-tool" aria-label="Добавить столбец" title="Добавить столбец справа"
          disabled={blocked} onClick={() => editor.chain().focus().addColumnAfter().run()}>+ столбец</button>
        <button type="button" className="rt-tool" aria-label="Удалить таблицу" title="Удалить таблицу"
          disabled={blocked} onClick={() => editor.chain().focus().deleteTable().run()}>Удалить таблицу</button>
      </>}
      <button type="button" className="rt-tool" aria-label="Горизонтальный разделитель" title="Горизонтальный разделитель"
        disabled={blocked} onClick={() => editor.chain().focus().setHorizontalRule().run()}>—</button>
      <select className="rt-select rt-special" aria-label="Вставить блок" disabled={blocked} defaultValue=""
        onChange={e => { const value = e.target.value; e.target.value = ''; insertSpecial(value) }}>
        <option value="" disabled>Вставить блок…</option>
        <option value="definition">Определение</option>
        <option value="callout">Пометка</option>
        <option value="formula">Формула</option>
        <option value="figure">Схема</option>
        <option value="reference">Переход к блоку</option>
      </select>
      <button type="button" className="rt-tool" aria-label="Сбросить форматирование" title="Сбросить форматирование"
        disabled={blocked} onClick={() => editor.chain().focus().unsetAllMarks().clearNodes().run()}>Сбросить</button>
      {linkOpen && <div className="rt-link-panel">
        <input type="url" aria-label="Адрес ссылки" placeholder="https://… или #якорь" value={linkUrl} disabled={blocked}
          onChange={e => setLinkUrl(e.target.value)} onKeyDown={e => { if (e.key === 'Enter') { e.preventDefault(); setLink() } }}/>
        <button type="button" className="primary" disabled={blocked} onClick={setLink}>Применить</button>
        <button type="button" disabled={blocked} onClick={() => { setLinkOpen(false); setLinkUrl('') }}>Отмена</button>
      </div>}
    </div>}
    {editorError && <div role="alert" className="note-error">{editorError}</div>}
    {editor ? <div className="rt-paper">
      <EditorContent editor={editor}/>
    </div> : <div className="rt-paper"><p className="study-hint">Загрузка редактора…</p></div>}
    <small className="study-hint">Выделите текст для форматирования. Tab внутри таблицы переходит между ячейками; ссылки и изображения сохраняются в конспекте и автономном HTML.</small>
    <p role="status" className="study-hint">{draftStatus}</p>
    <div className="tools note-savebar">
      <button type="button" className="primary" disabled={blocked || !editor} onClick={save}>Сохранить новую редакцию</button>
      <button type="button" disabled={busy} onClick={onCancel}>Закрыть редактор</button>
      <button type="button" disabled={!editor||pending} onClick={()=>{const d=snapshot(title,source);if(d)exportNoteDraft(d)}}>Скачать текущий черновик</button>
    </div>
  </div>
}
