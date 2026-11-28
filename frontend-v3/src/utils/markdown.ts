// Markdown 渲染唯一出口：marked 解析后必须经 DOMPurify 净化，才允许 v-html。
// 白名单按 PRD-M1 §4.5：必须保留代码块与表格，禁止 img/style/iframe/form 等。
import DOMPurify from 'dompurify'
import { marked } from 'marked'

marked.setOptions({ gfm: true, breaks: true })

const ALLOWED_TAGS = [
  'p',
  'br',
  'strong',
  'em',
  'del',
  'ul',
  'ol',
  'li',
  'blockquote',
  'code',
  'pre',
  'h1',
  'h2',
  'h3',
  'h4',
  'h5',
  'h6',
  'a',
  'table',
  'thead',
  'tbody',
  'tr',
  'th',
  'td',
  'hr',
]

const ALLOWED_ATTR = ['href', 'title', 'target', 'rel', 'class', 'colspan', 'rowspan', 'align']

const FORBID_TAGS = [
  'style',
  'iframe',
  'form',
  'input',
  'button',
  'img',
  'svg',
  'math',
  'script',
  'object',
  'embed',
]

const LANGUAGE_CLASS = /^language-[A-Za-z0-9_+#.-]+$/
let hooksInstalled = false

/** target/rel 由 hook 统一写入，不接受模型给的值；非 http(s) 链接剥掉 href。 */
function installHooks(): void {
  if (hooksInstalled) return
  hooksInstalled = true
  DOMPurify.addHook('afterSanitizeAttributes', (node) => {
    if (node.tagName === 'A') {
      const href = node.getAttribute('href') ?? ''
      if (/^https?:\/\//i.test(href)) {
        node.setAttribute('target', '_blank')
        node.setAttribute('rel', 'noopener noreferrer nofollow')
      } else {
        node.removeAttribute('href')
        node.removeAttribute('target')
        node.removeAttribute('rel')
      }
    }
    if (node.tagName === 'CODE' || node.tagName === 'PRE') {
      const className = node.getAttribute('class') ?? ''
      if (!LANGUAGE_CLASS.test(className)) node.removeAttribute('class')
    } else {
      node.removeAttribute('class')
    }
  })
}

export function renderMarkdown(source: string | null | undefined): string {
  if (!source) return ''
  installHooks()
  const html = marked.parse(source, { async: false }) as string
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS,
    ALLOWED_ATTR,
    FORBID_TAGS,
    ALLOW_DATA_ATTR: false,
  })
}
