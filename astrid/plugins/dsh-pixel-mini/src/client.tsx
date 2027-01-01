import React from 'react'
import { PixelOverlay, PixelPanelIcon, PixelPage } from './ui'
import { pixelStore } from './store'
import { PIXEL_LOCALES } from './locales'
import styles from './styles.css'

const STYLE_ATTRIBUTE = 'data-dsh-pixel-mini'

const plugin = {
  inject: ['slots', 'locale', 'layout', 'uiSession:sessionStatus'],
  apply(ctx: any) {
    ctx.effect(
      () => ctx.locale.register('pixelMini', PIXEL_LOCALES),
      'pixel-mini: locale',
    )
    ctx.effect(() => {
      const style = document.createElement('style')
      style.setAttribute(STYLE_ATTRIBUTE, '')
      style.textContent = styles
      document.head.appendChild(style)
      return () => style.remove()
    }, 'pixel-mini: styles')
    ctx.effect(() => pixelStore.attach(), 'pixel-mini: store')

    ctx.slots.inject('sidebar.panellist', () => ctx.slots.register({
      name: 'sidebar.panellist',
      id: 'pixel-mini',
      order: 5,
      label: () => ctx.locale.bind('pixelMini')('panel'),
    }, PixelPanelIcon))

    ctx.slots.inject('main', () => ctx.slots.register({
      name: 'main',
      key: 'pixel-mini',
    }, (props: any) => <PixelPage ctx={ctx} host={props} />))

    ctx.slots.inject('shell.overlay', () => ctx.slots.register({
      name: 'shell.overlay',
      id: 'pixel-mini',
      order: 100,
    }, (props: any) => <PixelOverlay ctx={ctx} host={props} />))
  },
}

export default plugin
