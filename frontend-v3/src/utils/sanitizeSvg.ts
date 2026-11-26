// 后端下发 SVG 的唯一渲染出口：先 DOMPurify 白名单净化，再允许 v-html。
// 说明：DOMPurify 的 ALLOWED_ATTR 以小写名匹配，浏览器解析 SVG 时会还原 viewBox 等驼峰属性。
import DOMPurify from 'dompurify'

/** 扫码入班二维码：仅允许 svg/path/g/rect 与派工指定属性。 */
const QR_TAGS = ['svg', 'path', 'g', 'rect']
const QR_ATTRS = ['xmlns', 'viewbox', 'd', 'fill', 'stroke', 'stroke-width', 'shape-rendering']

/** 图形验证码：后端渲染含 text/polyline/line/rect，属性更丰富但仍为纯静态几何。 */
const CAPTCHA_TAGS = ['svg', 'rect', 'polyline', 'line', 'text']
const CAPTCHA_ATTRS = [
  'xmlns',
  'viewbox',
  'width',
  'height',
  'role',
  'aria-label',
  'fill',
  'stroke',
  'stroke-width',
  'opacity',
  'points',
  'x1',
  'y1',
  'x2',
  'y2',
  'x',
  'y',
  'transform',
  'font-family',
  'font-size',
  'font-weight',
]

function sanitize(source: string | null | undefined, tags: string[], attrs: string[]): string {
  if (!source) return ''
  return DOMPurify.sanitize(source, {
    ALLOWED_TAGS: tags,
    ALLOWED_ATTR: attrs,
    // 禁止保留任何脚本/外链/样式能力
    FORBID_TAGS: ['script', 'style', 'foreignObject', 'image', 'use', 'a'],
    FORBID_ATTR: ['style', 'href', 'xlink:href'],
    // 注意：不能设 KEEP_CONTENT:false，否则 <text> 内的验证码字符会被清空。
  })
}

/** 教师端扫码入班二维码净化。 */
export function sanitizeQrSvg(svg: string | null | undefined): string {
  return sanitize(svg, QR_TAGS, QR_ATTRS)
}

/** 登录/注册页图形验证码净化。 */
export function sanitizeCaptchaSvg(svg: string | null | undefined): string {
  return sanitize(svg, CAPTCHA_TAGS, CAPTCHA_ATTRS)
}
