/**
 * ═══════════════════════════════════════════════════════
 * useWebGLGrading — Real-time WebGL2 video color grading
 * Draws video into a <canvas> with GLSL shaders (Filmora-style)
 * No API calls, no image overlay — pure GPU rendering
 * ═══════════════════════════════════════════════════════
 */
import { useRef, useEffect, useCallback } from 'react'
import { VERTEX_SHADER, FRAGMENT_SHADER, PARAM_UNIFORMS, VEC2_UNIFORMS } from '../../webgl/gradingShaders'
import { createMonotoneCubicSpline } from '../../utils/math/spline'

/**
 * Compile a WebGL shader from source.
 */
function compileShader(gl, source, type) {
  const shader = gl.createShader(type)
  gl.shaderSource(shader, source)
  gl.compileShader(shader)
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    const errorLog = gl.getShaderInfoLog(shader)
    console.error('[WebGL] Shader compile error:', errorLog)
    gl.deleteShader(shader)
    return null
  }
  return shader
}

/**
 * Create and link a WebGL program from vertex + fragment shaders.
 */
function createProgram(gl, vs, fs) {
  const prog = gl.createProgram()
  gl.attachShader(prog, vs)
  gl.attachShader(prog, fs)
  gl.linkProgram(prog)
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    const errorLog = gl.getProgramInfoLog(prog)
    console.error('[WebGL] Link error:', errorLog)
    gl.deleteProgram(prog)
    return null
  }
  return prog
}

/**
 * Hook: useWebGLGrading
 *
 * @param {React.Ref} canvasRef  — ref to the WebGL <canvas>
 * @param {React.Ref} videoRef   — ref to the <video> element
 * @param {object}    fgParams   — foreground grading params
 * @param {object}    bgParams   — background grading params
 * @param {object}    globalParams — global grading params
 * @param {string|null} maskDataUrl — base64 mask image URL (from SAM3/YOLO)
 * @param {boolean}   gradingActive — whether grading panel is open
 * @param {object|null} curvesData — curves data for L/R/G/B
 */
export default function useWebGLGrading(canvasRef, videoRef, fgParams, bgParams, globalParams, maskDataUrl, gradingActive, curvesData) {
  const glRef = useRef(null)
  const programRef = useRef(null)
  const videoTexRef = useRef(null)
  const maskTexRef = useRef(null)
  const curvesTexRef = useRef(null)
  const uniformsRef = useRef({})
  const rafRef = useRef(null)
  const vaoRef = useRef(null)
  const initDoneRef = useRef(false)

  // ═══ Initialize WebGL context + program ═══
  const initGL = useCallback(() => {
    const canvas = canvasRef.current
    if (!canvas || initDoneRef.current) return false
    const gl = canvas.getContext('webgl2', { premultipliedAlpha: false, alpha: false, preserveDrawingBuffer: true })
    if (!gl) {
      console.error('[WebGL] Could not create WebGL2 context')
      alert('[WebGL] Could not create WebGL2 context. Your browser might not support WebGL2.')
      return false
    }

    const vs = compileShader(gl, VERTEX_SHADER, gl.VERTEX_SHADER)
    const fs = compileShader(gl, FRAGMENT_SHADER, gl.FRAGMENT_SHADER)
    if (!vs || !fs) return false

    const prog = createProgram(gl, vs, fs)
    if (!prog) return false

    gl.useProgram(prog)

    // ── WebGL2 requires a VAO ──
    const vao = gl.createVertexArray()
    gl.bindVertexArray(vao)

    // ── Geometry: interleaved full-screen quad (pos.xy + uv.xy) ──
    const quadData = new Float32Array([
      // pos.x, pos.y, uv.x, uv.y
      -1, -1, 0, 1,
      1, -1, 1, 1,
      -1, 1, 0, 0,
      -1, 1, 0, 0,
      1, -1, 1, 1,
      1, 1, 1, 0,
    ])
    const vbo = gl.createBuffer()
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo)
    gl.bufferData(gl.ARRAY_BUFFER, quadData, gl.STATIC_DRAW)

    const STRIDE = 4 * 4 // 4 floats * 4 bytes
    const aPos = gl.getAttribLocation(prog, 'a_position')
    gl.enableVertexAttribArray(aPos)
    gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, STRIDE, 0)

    const aTex = gl.getAttribLocation(prog, 'a_texCoord')
    gl.enableVertexAttribArray(aTex)
    gl.vertexAttribPointer(aTex, 2, gl.FLOAT, false, STRIDE, 2 * 4)

    // ── Video texture ──
    const videoTex = gl.createTexture()
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_2D, videoTex)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
    // Initialize with 1x1 black pixel to prevent WebGL2 incomplete texture abort
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0, 0, 0, 255]))
    gl.uniform1i(gl.getUniformLocation(prog, 'u_video'), 0)

    // ── Mask texture ──
    const maskTex = gl.createTexture()
    gl.activeTexture(gl.TEXTURE1)
    gl.bindTexture(gl.TEXTURE_2D, maskTex)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
    // Initialize with 1x1 transparent pixel to prevent WebGL2 incomplete texture abort
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0, 0, 0, 0]))
    gl.uniform1i(gl.getUniformLocation(prog, 'u_mask'), 1)

    // ── Curves LUT texture (256x1 RGBA) ──
    const curvesTex = gl.createTexture()
    gl.activeTexture(gl.TEXTURE2)
    gl.bindTexture(gl.TEXTURE_2D, curvesTex)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)

    // Initialize identity curve LUT (input = output)
    const identityLut = new Uint8Array(256 * 4)
    for (let i = 0; i < 256; i++) {
      identityLut[i * 4 + 0] = i  // R
      identityLut[i * 4 + 1] = i  // G
      identityLut[i * 4 + 2] = i  // B
      identityLut[i * 4 + 3] = i  // A (Master/Luma)
    }
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, identityLut)
    gl.uniform1i(gl.getUniformLocation(prog, 'u_curves'), 2)

    // ── Cache all uniform locations ──
    const uniforms = {}
    const prefixes = ['u_g_', 'u_fg_', 'u_bg_']
    for (const pfx of prefixes) {
      for (const p of PARAM_UNIFORMS) {
        uniforms[pfx + p] = gl.getUniformLocation(prog, pfx + p)
      }
      for (const v of VEC2_UNIFORMS) {
        uniforms[pfx + v] = gl.getUniformLocation(prog, pfx + v)
      }
      // HSL Array Uniform
      uniforms[pfx + 'hsl'] = gl.getUniformLocation(prog, pfx + 'hsl')
    }
    uniforms.u_hasMask = gl.getUniformLocation(prog, 'u_hasMask')
    uniforms.u_resolution = gl.getUniformLocation(prog, 'u_resolution')

    glRef.current = gl
    programRef.current = prog
    vaoRef.current = vao
    videoTexRef.current = videoTex
    maskTexRef.current = maskTex
    curvesTexRef.current = curvesTex
    uniformsRef.current = uniforms
    initDoneRef.current = true

    console.log('[WebGL] ✅ Grading pipeline initialized (WebGL2 + VAO + interleaved VBO)')
    return true
  }, [canvasRef])

  // ═══ Update mask texture when maskDataUrl changes ═══
  useEffect(() => {
    const gl = glRef.current
    if (!gl || !maskTexRef.current) return

    if (!maskDataUrl) {
      // Clear mask — set uniform to false
      gl.useProgram(programRef.current)
      gl.uniform1i(uniformsRef.current.u_hasMask, 0)
      return
    }

    const img = new Image()
    img.onload = () => {
      gl.activeTexture(gl.TEXTURE1)
      gl.bindTexture(gl.TEXTURE_2D, maskTexRef.current)
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img)
      gl.useProgram(programRef.current)
      gl.uniform1i(uniformsRef.current.u_hasMask, 1)
    }
    img.src = maskDataUrl
  }, [maskDataUrl])

  // ═══ Update Curves LUT when curvesData changes ═══
  useEffect(() => {
    const gl = glRef.current
    if (!gl || !curvesTexRef.current) return

    const lut = new Uint8Array(256 * 4)

    // Evaluate spline safely — fallback to identity
    const evaluate = (points) => {
      if (!points || points.length < 2) return (x) => x
      const xs = points.map(p => p[0])
      const ys = points.map(p => p[1])
      return createMonotoneCubicSpline(xs, ys)
    }

    const curves = curvesData || {}
    const masterFn = evaluate(curves.master)
    const rFn = evaluate(curves.red)
    const gFn = evaluate(curves.green)
    const bFn = evaluate(curves.blue)

    for (let i = 0; i < 256; i++) {
      const x = i / 255.0
      lut[i * 4 + 0] = Math.max(0, Math.min(255, Math.round(rFn(x) * 255)))
      lut[i * 4 + 1] = Math.max(0, Math.min(255, Math.round(gFn(x) * 255)))
      lut[i * 4 + 2] = Math.max(0, Math.min(255, Math.round(bFn(x) * 255)))
      lut[i * 4 + 3] = Math.max(0, Math.min(255, Math.round(masterFn(x) * 255)))
    }

    // Push to TEXTURE2
    gl.activeTexture(gl.TEXTURE2)
    gl.bindTexture(gl.TEXTURE_2D, curvesTexRef.current)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 256, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, lut)
  }, [curvesData])

  // ═══ Set float/vec2/vec3 uniforms from React params ═══
  const pushUniforms = useCallback((gl, prog, uniforms, prefix, params) => {
    if (!params) return
    gl.useProgram(prog)
    for (const p of PARAM_UNIFORMS) {
      const loc = uniforms[prefix + p]
      if (loc) gl.uniform1f(loc, parseFloat(params[p]) || 0)
    }
    // vec2 uniforms: lift, gamma_wheel, gain
    const liftLoc = uniforms[prefix + 'lift']
    if (liftLoc) {
      const lift = params.lift || {}
      gl.uniform2f(liftLoc, parseFloat(lift.a) || 0, parseFloat(lift.b) || 0)
    }
    const gammaLoc = uniforms[prefix + 'gamma']
    if (gammaLoc) {
      const gw = params.gamma_wheel || {}
      gl.uniform2f(gammaLoc, parseFloat(gw.a) || 0, parseFloat(gw.b) || 0)
    }
    const gainLoc = uniforms[prefix + 'gain']
    if (gainLoc) {
      const gn = params.gain || {}
      gl.uniform2f(gainLoc, parseFloat(gn.a) || 0, parseFloat(gn.b) || 0)
    }

    // vec3 array for HSL
    const hslLoc = uniforms[prefix + 'hsl']
    if (hslLoc) {
      const colors = ['red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'purple', 'magenta']
      const arr = new Float32Array(24) // 8 colors * 3 values (h, s, l)
      for (let i = 0; i < 8; i++) {
        const c = colors[i]
        arr[i * 3 + 0] = parseFloat(params[`hsl_${c}_num_h`]) || 0
        arr[i * 3 + 1] = parseFloat(params[`hsl_${c}_num_s`]) || 0
        arr[i * 3 + 2] = parseFloat(params[`hsl_${c}_num_l`]) || 0
      }
      gl.uniform3fv(hslLoc, arr)
    }
  }, [])

  // ═══ Render loop ═══
  const render = useCallback(() => {
    const gl = glRef.current
    const video = videoRef.current
    const canvas = canvasRef.current
    const prog = programRef.current

    if (!gl || !video || !canvas || !prog) return

    // Resize canvas to match video dimensions or fallback to container size
    const w = video.videoWidth || canvas.clientWidth || 640
    const h = video.videoHeight || canvas.clientHeight || 360
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w
      canvas.height = h
    }

    gl.viewport(0, 0, canvas.width, canvas.height)
    gl.useProgram(programRef.current)

    // Update video texture
    gl.activeTexture(gl.TEXTURE0)
    gl.bindTexture(gl.TEXTURE_2D, videoTexRef.current)
    let videoReady = false;
    try {
      if (video.readyState >= 2) {
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, video)
        videoReady = true
      }
    } catch (e) {
      // Ignored: video texture might not be ready yet across cross-origins
    }

    // Push all uniform params
    const u = uniformsRef.current
    pushUniforms(gl, programRef.current, u, 'u_g_', globalParams)
    pushUniforms(gl, programRef.current, u, 'u_fg_', fgParams)
    pushUniforms(gl, programRef.current, u, 'u_bg_', bgParams)

    // Resolution for vignette
    gl.uniform2f(u.u_resolution, canvas.width, canvas.height)

    // Bind VAO & Draw
    if (vaoRef.current) gl.bindVertexArray(vaoRef.current)
    gl.drawArrays(gl.TRIANGLES, 0, 6)
  }, [canvasRef, videoRef, fgParams, bgParams, globalParams, pushUniforms])

  // ═══ Animation frame loop ═══
  useEffect(() => {
    if (!gradingActive) {
      // When grading is not active, stop rendering and hide canvas
      if (rafRef.current) {
        cancelAnimationFrame(rafRef.current)
        rafRef.current = null
      }
      return
    }

    // Initialize WebGL on first activation
    if (!initDoneRef.current) {
      if (!initGL()) return
    }

    let running = true
    function tick() {
      if (!running) return
      render()
      rafRef.current = requestAnimationFrame(tick)
    }
    tick()

    return () => {
      running = false
      if (rafRef.current) {
        cancelAnimationFrame(rafRef.current)
        rafRef.current = null
      }
    }
  }, [gradingActive, initGL, render])

  // ═══ Cleanup on unmount ═══
  useEffect(() => {
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current)
      const gl = glRef.current
      if (gl) {
        if (videoTexRef.current) gl.deleteTexture(videoTexRef.current)
        if (maskTexRef.current) gl.deleteTexture(maskTexRef.current)
        if (curvesTexRef.current) gl.deleteTexture(curvesTexRef.current)
        if (programRef.current) gl.deleteProgram(programRef.current)
      }
      initDoneRef.current = false
    }
  }, [])

  return { render, initGL }
}
