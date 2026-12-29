/* chandratlas — the south pole in relief.

   A WebGL2 height-field of the LOLA elevation model. The mesh carries the
   silhouette; the normal at every pixel is taken from the height texture
   itself, so craters stay sharp between mesh posts.

   What this view is not: it does not cast shadows. Lighting here is local
   shading from the surface normal, so a low Sun darkens slopes facing away
   from it but no peak throws shade across a crater floor. The permanently
   shadowed mask drawn over the terrain is the real answer, from the horizon
   search in illumination.py, not from anything this page computes.

   Being a WebGL page it needs to be served: browsers refuse to upload an
   image loaded over file:// into a texture. index.html and atlas.html still
   open from disk. */

(function () {
  'use strict';

  var EXTENT_KM = 608.0;          /* 950 posts x 640 m */
  var canvas = document.getElementById('scene');
  if (!canvas) return;

  var gl = canvas.getContext('webgl2', { antialias: true, alpha: false });
  var fallback = document.getElementById('no-webgl');
  if (!gl) { if (fallback) fallback.hidden = false; return; }

  var MESH = 640;                 /* vertices per side */
  var state = {
    azimuth: 0.6, elevation: 0.62, distance: 720,
    exaggeration: 4, sunAzimuth: 315, sunElevation: 22, psr: true, photo: 0, range: null
  };

  /* ------------------------------------------------------------- shaders */

  var VERT = `#version 300 es
  in vec2 a_uv;
  uniform sampler2D u_height;
  uniform mat4 u_mvp;
  uniform vec2 u_range;      /* min, max in km */
  uniform float u_exag;
  out vec2 v_uv;

  float heightKm(vec2 uv) {
    vec3 t = texture(u_height, uv).rgb;
    float n = (t.r * 255.0 * 256.0 + t.g * 255.0) / 65535.0;
    return mix(u_range.x, u_range.y, n);
  }

  void main() {
    v_uv = a_uv;
    vec3 p = vec3((a_uv.x - 0.5) * ${EXTENT_KM.toFixed(1)},
                  -(a_uv.y - 0.5) * ${EXTENT_KM.toFixed(1)},
                  heightKm(a_uv) * u_exag);
    gl_Position = u_mvp * vec4(p, 1.0);
  }`;

  var FRAG = `#version 300 es
  precision highp float;
  in vec2 v_uv;
  uniform sampler2D u_height;
  uniform sampler2D u_photo;
  uniform vec2 u_range;
  uniform float u_exag;
  uniform float u_texel;        /* 1 / texture size */
  uniform vec3 u_sun;
  uniform bool u_psr;
  uniform float u_photoMix;     /* 0 regolith tone, 1 LROC photograph */
  out vec4 fragColor;

  float heightKm(vec2 uv) {
    vec3 t = texture(u_height, uv).rgb;
    float n = (t.r * 255.0 * 256.0 + t.g * 255.0) / 65535.0;
    return mix(u_range.x, u_range.y, n);
  }

  void main() {
    float step = u_texel;
    float spacing = ${EXTENT_KM.toFixed(1)} * step;   /* km between samples */

    float hl = heightKm(v_uv - vec2(step, 0.0)) * u_exag;
    float hr = heightKm(v_uv + vec2(step, 0.0)) * u_exag;
    float hd = heightKm(v_uv - vec2(0.0, step)) * u_exag;
    float hu = heightKm(v_uv + vec2(0.0, step)) * u_exag;

    vec3 normal = normalize(vec3(hl - hr, hu - hd, 2.0 * spacing));

    /* Regolith is backscattering, so a plain Lambert looks too glossy at
       grazing light. A Lommel-Seeliger term with a Lambert share is the
       usual cheap stand-in. */
    float mu0 = max(dot(normal, u_sun), 0.0);
    float mu = max(normal.z, 0.05);
    float lommel = mu0 / (mu0 + mu);
    float shade = mix(mu0, lommel, 0.65);

    vec3 regolith = vec3(0.62, 0.60, 0.58);
    vec3 colour = regolith * (0.055 + 0.945 * shade);

    if (u_photoMix > 0.0) {
      /* The mosaic already carries the Sun it was taken under, so shading it
         again would light it twice. A light touch keeps the landform legible
         in three dimensions without inventing illumination. */
      float albedo = texture(u_photo, vec2(v_uv.x, v_uv.y)).r;
      vec3 photo = vec3(albedo) * mix(1.0, 0.35 + 0.65 * shade, 0.45);
      colour = mix(colour, photo, u_photoMix);
    }

    if (u_psr && texture(u_height, v_uv).b > 0.5) {
      colour = mix(colour, vec3(0.91, 0.37, 0.82), 0.72);
    }

    fragColor = vec4(pow(colour, vec3(0.4545)), 1.0);
  }`;

  function compile(type, source) {
    var s = gl.createShader(type);
    gl.shaderSource(s, source.replace(/^\s+/gm, ''));
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      throw new Error(gl.getShaderInfoLog(s));
    }
    return s;
  }

  var program = gl.createProgram();
  gl.attachShader(program, compile(gl.VERTEX_SHADER, VERT));
  gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FRAG));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    throw new Error(gl.getProgramInfoLog(program));
  }
  gl.useProgram(program);

  var uni = {};
  ['u_mvp', 'u_height', 'u_photo', 'u_range', 'u_exag', 'u_texel', 'u_sun', 'u_psr',
   'u_photoMix'].forEach(function (n) {
    uni[n] = gl.getUniformLocation(program, n);
  });

  /* ---------------------------------------------------------------- mesh */

  (function buildMesh() {
    var uv = new Float32Array(MESH * MESH * 2);
    var i = 0, r, c;
    for (r = 0; r < MESH; r++) {
      for (c = 0; c < MESH; c++) {
        uv[i++] = c / (MESH - 1);
        uv[i++] = r / (MESH - 1);
      }
    }
    var buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, uv, gl.STATIC_DRAW);
    var loc = gl.getAttribLocation(program, 'a_uv');
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);

    var quads = (MESH - 1) * (MESH - 1);
    var index = new Uint32Array(quads * 6);
    var k = 0;
    for (r = 0; r < MESH - 1; r++) {
      for (c = 0; c < MESH - 1; c++) {
        var a = r * MESH + c, b = a + 1, d = a + MESH, e = d + 1;
        index[k++] = a; index[k++] = d; index[k++] = b;
        index[k++] = b; index[k++] = d; index[k++] = e;
      }
    }
    var ibo = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, index, gl.STATIC_DRAW);
    state.indexCount = index.length;
  })();

  /* ------------------------------------------------------------- matrices */

  function multiply(a, b) {
    var out = new Float32Array(16), i, j, k, sum;
    for (i = 0; i < 4; i++) {
      for (j = 0; j < 4; j++) {
        sum = 0;
        for (k = 0; k < 4; k++) sum += a[k * 4 + j] * b[i * 4 + k];
        out[i * 4 + j] = sum;
      }
    }
    return out;
  }

  function perspective(fovy, aspect, near, far) {
    var f = 1 / Math.tan(fovy / 2);
    var out = new Float32Array(16);
    out[0] = f / aspect; out[5] = f;
    out[10] = (far + near) / (near - far); out[11] = -1;
    out[14] = 2 * far * near / (near - far);
    return out;
  }

  function lookAt(eye, centre, up) {
    var z = norm([eye[0] - centre[0], eye[1] - centre[1], eye[2] - centre[2]]);
    var x = norm(cross(up, z));
    var y = cross(z, x);
    return new Float32Array([
      x[0], y[0], z[0], 0,
      x[1], y[1], z[1], 0,
      x[2], y[2], z[2], 0,
      -dot(x, eye), -dot(y, eye), -dot(z, eye), 1
    ]);
  }

  function cross(a, b) {
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function norm(a) {
    var l = Math.hypot(a[0], a[1], a[2]) || 1;
    return [a[0] / l, a[1] / l, a[2] / l];
  }

  /* ---------------------------------------------------------------- draw */

  var ready = false;

  function render() {
    var width = canvas.clientWidth, height = canvas.clientHeight;
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (canvas.width !== width * dpr || canvas.height !== height * dpr) {
      canvas.width = width * dpr;
      canvas.height = height * dpr;
    }
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0.035, 0.047, 0.059, 1);
    gl.enable(gl.DEPTH_TEST);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    if (!ready) return;

    var ce = Math.cos(state.elevation), se = Math.sin(state.elevation);
    var eye = [
      state.distance * ce * Math.cos(state.azimuth),
      state.distance * ce * Math.sin(state.azimuth),
      state.distance * se
    ];
    var view = lookAt(eye, [0, 0, 0], [0, 0, 1]);
    var proj = perspective(Math.PI / 5, canvas.width / canvas.height, 2, 6000);

    var sunAz = state.sunAzimuth * Math.PI / 180;
    var sunEl = state.sunElevation * Math.PI / 180;

    gl.uniformMatrix4fv(uni.u_mvp, false, multiply(proj, view));
    gl.uniform1f(uni.u_exag, state.exaggeration);
    gl.uniform3f(uni.u_sun,
      Math.cos(sunEl) * Math.sin(sunAz),
      Math.cos(sunEl) * Math.cos(sunAz),
      Math.sin(sunEl));
    gl.uniform1i(uni.u_psr, state.psr ? 1 : 0);
    gl.uniform1f(uni.u_photoMix, state.photo);
    gl.drawElements(gl.TRIANGLES, state.indexCount, gl.UNSIGNED_INT, 0);
  }

  var frame = null;
  function invalidate() {
    if (frame) return;
    frame = requestAnimationFrame(function () { frame = null; render(); });
  }

  /* -------------------------------------------------------------- texture */

  function load(meta) {
    state.range = meta;
    var image = new Image();
    image.onload = function () {
      var texture = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, image);

      gl.uniform1i(uni.u_height, 0);
      gl.uniform2f(uni.u_range, meta.height_min_m / 1000, meta.height_max_m / 1000);
      gl.uniform1f(uni.u_texel, 1 / meta.size);
      ready = true;
      var loading = document.getElementById('loading');
      if (loading) loading.hidden = true;
      invalidate();
    };
    image.onerror = function () {
      var loading = document.getElementById('loading');
      if (loading) loading.textContent = 'The height texture did not load. This page must be served, not opened from disk.';
    };
    image.src = 'map/heightmap.png';
  }

  fetch('map/heightmap.json')
    .then(function (r) { return r.json(); })
    .then(load)
    .catch(function () {
      /* the sidecar is a convenience; the values below are its contents */
      load({ size: 950, height_min_m: -7242.6, height_max_m: 7006.6, metres_per_post: 640 });
    });

  /* --------------------------------------------------------------- input */

  var dragging = null;
  canvas.addEventListener('pointerdown', function (e) {
    canvas.setPointerCapture(e.pointerId);
    dragging = { x: e.clientX, y: e.clientY };
    canvas.classList.add('dragging');
  });
  canvas.addEventListener('pointermove', function (e) {
    if (!dragging) return;
    state.azimuth -= (e.clientX - dragging.x) * 0.006;
    state.elevation = Math.max(0.06, Math.min(1.5, state.elevation + (e.clientY - dragging.y) * 0.005));
    dragging = { x: e.clientX, y: e.clientY };
    invalidate();
  });
  function stop(e) {
    dragging = null;
    canvas.classList.remove('dragging');
    if (e && e.pointerId !== undefined && canvas.hasPointerCapture(e.pointerId)) {
      canvas.releasePointerCapture(e.pointerId);
    }
  }
  canvas.addEventListener('pointerup', stop);
  canvas.addEventListener('pointercancel', stop);
  canvas.addEventListener('wheel', function (e) {
    e.preventDefault();
    state.distance = Math.max(120, Math.min(2600, state.distance * Math.pow(1.0012, e.deltaY)));
    invalidate();
  }, { passive: false });

  canvas.addEventListener('keydown', function (e) {
    var handled = true;
    switch (e.key) {
      case 'ArrowLeft': state.azimuth += 0.1; break;
      case 'ArrowRight': state.azimuth -= 0.1; break;
      case 'ArrowUp': state.elevation = Math.min(1.5, state.elevation + 0.06); break;
      case 'ArrowDown': state.elevation = Math.max(0.06, state.elevation - 0.06); break;
      case '+': case '=': state.distance = Math.max(120, state.distance / 1.15); break;
      case '-': case '_': state.distance = Math.min(2600, state.distance * 1.15); break;
      default: handled = false;
    }
    if (handled) { e.preventDefault(); invalidate(); }
  });

  /* ------------------------------------------------------------ controls */

  function bind(id, key, readout, format) {
    var input = document.getElementById(id);
    var out = readout ? document.getElementById(readout) : null;
    if (!input) return;
    function sync() {
      state[key] = parseFloat(input.value);
      if (out) out.textContent = format ? format(state[key]) : input.value;
      invalidate();
    }
    input.addEventListener('input', sync);
    sync();
  }

  bind('exag', 'exaggeration', 'exag-value', function (v) { return v.toFixed(1) + '\u00D7'; });
  bind('sun-az', 'sunAzimuth', 'sun-az-value', function (v) { return v.toFixed(0) + '\u00B0'; });
  bind('sun-el', 'sunElevation', 'sun-el-value', function (v) { return v.toFixed(2) + '\u00B0'; });

  var photoLoaded = false;
  function loadPhoto(then) {
    if (photoLoaded) { then(); return; }
    var image = new Image();
    image.onload = function () {
      var texture = gl.createTexture();
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, image);
      gl.useProgram(program);
      gl.uniform1i(uni.u_photo, 1);
      photoLoaded = true;
      then();
    };
    image.onerror = then;
    image.src = 'map/photo.jpg';
  }

  Array.prototype.forEach.call(document.querySelectorAll('[name="surface"]'), function (input) {
    input.addEventListener('change', function () {
      var chosen = document.querySelector('[name="surface"]:checked');
      var wantPhoto = chosen && chosen.value === 'photo';
      if (wantPhoto) {
        loadPhoto(function () { state.photo = 1; invalidate(); });
      } else {
        state.photo = 0;
        invalidate();
      }
    });
  });

  var psrToggle = document.getElementById('psr-toggle');
  if (psrToggle) psrToggle.addEventListener('change', function () {
    state.psr = psrToggle.checked;
    invalidate();
  });

  var realSun = document.getElementById('real-sun');
  if (realSun) realSun.addEventListener('click', function () {
    var el = document.getElementById('sun-el');
    el.value = 1.54;
    el.dispatchEvent(new Event('input'));
  });

  window.addEventListener('resize', invalidate);
  invalidate();
})();
