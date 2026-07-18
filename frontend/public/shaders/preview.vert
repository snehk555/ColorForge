#version 300 es
//  PREVIEW.VERT — Vertex Shader for Full-Screen Quad
//  Used by DynGPURenderer for dynamic crop preview

in vec2 a_position;
in vec2 a_texCoord;
out vec2 v_texCoord;

void main() {
  gl_Position = vec4(a_position, 0.0, 1.0);
  v_texCoord = a_texCoord;
}
