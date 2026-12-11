import { encode } from 'uqr'

/**
 * The QR code's modules (true = dark). Medium error correction survives a phone screen
 * photographed at an angle; the border is the quiet zone scanners need.
 */
export function modules(text: string): boolean[][] {
  return encode(text, { ecc: 'M', border: 2 }).data
}

/** The same QR code as a PNG picture, for saving or sending. */
export async function qrPicture(text: string, scale = 12): Promise<Blob> {
  const data = modules(text)
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = data.length * scale
  const context = canvas.getContext('2d')
  if (!context) {
    throw new Error('canvas is not available')
  }
  context.fillStyle = '#fff'
  context.fillRect(0, 0, canvas.width, canvas.height)
  context.fillStyle = '#000'
  data.forEach((row, y) => {
    row.forEach((dark, x) => {
      if (dark) context.fillRect(x * scale, y * scale, scale, scale)
    })
  })
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob)
      else reject(new Error('the picture could not be made'))
    }, 'image/png')
  })
}
