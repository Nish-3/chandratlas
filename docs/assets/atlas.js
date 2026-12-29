/* chandratlas — the south polar sheet.

   Geometry mirrors src/chandratlas/projection.py, which is pinned by
   tests/test_projection.py against the PDS catalogue DSMAP_POLAR.CAT.

     plane units  the rendered raster, 1900 x 1900, each unit one output
                  pixel of 320 m at the pole
     pole         plane (950, 950)
     longitude 0  straight up; 90 East to the right

   No dependencies, no fetch, no canvas reads: the page has to work opened
   from disk as well as served. */

(function () {
  'use strict';

  var MOON_RADIUS_M = 1737400;
  var SIZE = 1900;                 /* raster edge, in plane units */
  var CENTRE = SIZE / 2;           /* the pole */
  var METRES_PER_UNIT = 320;       /* 80 m/px elevation model, downsampled 4x */
  var MIN_SCALE = 0.2, MAX_SCALE = 14;

  var viewport = document.getElementById('viewport');
  var plane = document.getElementById('plane');
  var grat = document.getElementById('graticule');
  if (!viewport || !plane || !grat) return;

  var readLat = document.getElementById('read-lat');
  var readLon = document.getElementById('read-lon');
  var readPole = document.getElementById('read-pole');
  var barLabel = document.getElementById('scale-label');
  var barRule = document.getElementById('scale-rule');

  var scale = 1, tx = 0, ty = 0;

  /* ----------------------------------------------------------- geometry */

  function radiusFromLatitude(latDeg) {
    var colat = (90 - Math.abs(latDeg)) * Math.PI / 360;
    return 2 * MOON_RADIUS_M * Math.tan(colat);
  }

  function latitudeFromRadius(metres) {
    return 2 * Math.atan(metres / (2 * MOON_RADIUS_M)) * 180 / Math.PI - 90;
  }

  /* plane units -> east longitude in [0,360) and latitude in degrees */
  function planeToLonLat(u, v) {
    var x = (u - CENTRE) * METRES_PER_UNIT;
    var y = -(v - CENTRE) * METRES_PER_UNIT;
    var r = Math.sqrt(x * x + y * y);
    var lon = Math.atan2(x, y) * 180 / Math.PI;
    return { lon: (lon + 360) % 360, lat: latitudeFromRadius(r), radius: r };
  }

  function latitudeToUnits(latDeg) {
    return radiusFromLatitude(latDeg) / METRES_PER_UNIT;
  }

  /* ------------------------------------------------------------ drawing */

  function svg(name, attrs) {
    var node = document.createElementNS('http://www.w3.org/2000/svg', name);
    for (var key in attrs) node.setAttribute(key, attrs[key]);
    return node;
  }

  function buildGraticule() {
    var outer = latitudeToUnits(-80);
    var frag = document.createDocumentFragment();
    var lines = [];
    var lat, lon, i;

    for (lat = -88; lat <= -80; lat += 2) {
      lines.push(['circle', {
        cx: CENTRE, cy: CENTRE, r: latitudeToUnits(lat),
        class: lat === -80 ? 'ring edge' : 'ring'
      }]);
    }

    for (lon = 0; lon < 360; lon += 30) {
      var a = lon * Math.PI / 180;
      lines.push(['line', {
        x1: CENTRE, y1: CENTRE,
        x2: CENTRE + outer * Math.sin(a),
        y2: CENTRE - outer * Math.cos(a),
        class: lon % 90 === 0 ? 'spoke cardinal' : 'spoke'
      }]);
    }

    /* Cased: a dark copy of every line under a light one, so the graticule
       reads over bright relief, black crater floors and magenta alike. A
       drop-shadow filter does the same job and costs a full-surface repaint
       on every pan. */
    var casing = svg('g', { class: 'casing' });
    var face = svg('g', { class: 'face' });
    for (i = 0; i < lines.length; i++) {
      casing.appendChild(svg(lines[i][0], lines[i][1]));
      face.appendChild(svg(lines[i][0], lines[i][1]));
    }
    frag.appendChild(casing);
    frag.appendChild(face);

    for (lat = -88; lat <= -82; lat += 2) {
      var t = svg('text', {
        x: CENTRE + 4, y: CENTRE - latitudeToUnits(lat), class: 'glabel'
      });
      t.textContent = Math.abs(lat) + '\u00B0S';
      frag.appendChild(t);
    }

    for (lon = 0; lon < 360; lon += 90) {
      var b = lon * Math.PI / 180;
      var lt = svg('text', {
        x: CENTRE + (outer + 22) * Math.sin(b),
        y: CENTRE - (outer + 22) * Math.cos(b),
        class: 'glabel cardinal-label'
      });
      lt.textContent = lon === 0 ? '0\u00B0' : lon + '\u00B0E';
      frag.appendChild(lt);
    }

    grat.appendChild(frag);
  }

  /* -------------------------------------------------------------- view */

  function clamp(value, low, high) {
    return value < low ? low : value > high ? high : value;
  }

  function apply() {
    plane.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale + ')';
    grat.style.setProperty('--glabel-size', (11 / scale) + 'px');
    drawScaleBar();
  }

  function zoomAbout(px, py, factor) {
    var next = clamp(scale * factor, MIN_SCALE, MAX_SCALE);
    if (next === scale) return;
    tx = px - (px - tx) * (next / scale);
    ty = py - (py - ty) * (next / scale);
    scale = next;
    apply();
  }

  function fit() {
    var box = viewport.getBoundingClientRect();
    scale = Math.min(box.width, box.height) / SIZE * 0.94;
    tx = (box.width - SIZE * scale) / 2;
    ty = (box.height - SIZE * scale) / 2;
    apply();
  }

  function drawScaleBar() {
    if (!barRule || !barLabel) return;
    var metresPerPixel = METRES_PER_UNIT / scale;
    var targets = [1, 2, 5, 10, 20, 50, 100, 200, 500];
    var chosen = targets[0], i;
    for (i = 0; i < targets.length; i++) {
      if (targets[i] * 1000 / metresPerPixel <= 190) chosen = targets[i];
    }
    barRule.style.width = (chosen * 1000 / metresPerPixel) + 'px';
    barLabel.textContent = chosen + ' km';
  }

  /* ------------------------------------------------------------ readout */

  function sexagesimal(valueDeg) {
    var whole = Math.floor(Math.abs(valueDeg));
    var minutes = (Math.abs(valueDeg) - whole) * 60;
    return whole + '\u00B0 ' + minutes.toFixed(1) + '\u2032';
  }

  function report(clientX, clientY) {
    if (!readLat) return;
    var box = viewport.getBoundingClientRect();
    var u = (clientX - box.left - tx) / scale;
    var v = (clientY - box.top - ty) / scale;
    var at = planeToLonLat(u, v);

    if (at.lat > -79.5 || at.lat < -90) {
      readLat.textContent = readLon.textContent = readPole.textContent = '\u2014';
      return;
    }
    readLat.textContent = sexagesimal(at.lat) + ' S';
    readLon.textContent = sexagesimal(at.lon) + ' E';
    readPole.textContent = (at.radius / 1000).toFixed(1) + ' km';
  }

  /* ------------------------------------------------------------- input */

  var pointers = {}, pinch = null;

  viewport.addEventListener('pointerdown', function (event) {
    viewport.setPointerCapture(event.pointerId);
    pointers[event.pointerId] = { x: event.clientX, y: event.clientY };
    viewport.classList.add('dragging');
    var ids = Object.keys(pointers);
    if (ids.length === 2) {
      var a = pointers[ids[0]], b = pointers[ids[1]];
      pinch = { distance: Math.hypot(a.x - b.x, a.y - b.y), scale: scale };
    }
  });

  viewport.addEventListener('pointermove', function (event) {
    var previous = pointers[event.pointerId];
    report(event.clientX, event.clientY);
    if (!previous) return;

    var ids = Object.keys(pointers);
    if (ids.length === 2 && pinch) {
      pointers[event.pointerId] = { x: event.clientX, y: event.clientY };
      var a = pointers[ids[0]], b = pointers[ids[1]];
      var distance = Math.hypot(a.x - b.x, a.y - b.y);
      if (pinch.distance > 0) {
        var box = viewport.getBoundingClientRect();
        zoomAbout((a.x + b.x) / 2 - box.left, (a.y + b.y) / 2 - box.top,
                  (distance / pinch.distance) * (pinch.scale / scale));
        pinch.distance = distance;
        pinch.scale = scale;
      }
      return;
    }

    tx += event.clientX - previous.x;
    ty += event.clientY - previous.y;
    pointers[event.pointerId] = { x: event.clientX, y: event.clientY };
    apply();
  });

  function release(event) {
    delete pointers[event.pointerId];
    if (Object.keys(pointers).length < 2) pinch = null;
    if (!Object.keys(pointers).length) viewport.classList.remove('dragging');
  }
  viewport.addEventListener('pointerup', release);
  viewport.addEventListener('pointercancel', release);

  viewport.addEventListener('wheel', function (event) {
    event.preventDefault();
    var box = viewport.getBoundingClientRect();
    zoomAbout(event.clientX - box.left, event.clientY - box.top,
              Math.pow(0.999, event.deltaY));
  }, { passive: false });

  viewport.addEventListener('dblclick', function (event) {
    var box = viewport.getBoundingClientRect();
    zoomAbout(event.clientX - box.left, event.clientY - box.top, 1.8);
  });

  viewport.addEventListener('keydown', function (event) {
    var step = event.shiftKey ? 160 : 40;
    var handled = true;
    switch (event.key) {
      case 'ArrowLeft':  tx += step; break;
      case 'ArrowRight': tx -= step; break;
      case 'ArrowUp':    ty += step; break;
      case 'ArrowDown':  ty -= step; break;
      case '+': case '=': zoomAbout(viewport.clientWidth / 2, viewport.clientHeight / 2, 1.3); return;
      case '-': case '_': zoomAbout(viewport.clientWidth / 2, viewport.clientHeight / 2, 1 / 1.3); return;
      case '0': fit(); return;
      default: handled = false;
    }
    if (handled) { event.preventDefault(); apply(); }
  });

  /* ------------------------------------------------------------ controls */

  Array.prototype.forEach.call(document.querySelectorAll('[data-layer]'), function (input) {
    input.addEventListener('change', function () {
      var chosen = document.querySelector('[data-layer]:checked');
      Array.prototype.forEach.call(plane.querySelectorAll('.base'), function (img) {
        var wanted = !!chosen && img.dataset.name === chosen.value;
        /* the other grounds are only fetched once someone asks for one */
        if (wanted && !img.getAttribute('src') && img.dataset.src) {
          img.setAttribute('src', img.dataset.src);
        }
        img.classList.toggle('on', wanted);
      });
    });
  });

  Array.prototype.forEach.call(document.querySelectorAll('[data-toggle]'), function (input) {
    input.addEventListener('change', function () {
      var target = document.getElementById(input.dataset.toggle);
      if (!target) return;
      if (input.checked && !target.getAttribute('src') && target.dataset.src) {
        target.setAttribute('src', target.dataset.src);
      }
      target.classList.toggle('on', input.checked);
    });
  });

  var zoomIn = document.getElementById('zoom-in');
  var zoomOut = document.getElementById('zoom-out');
  var reset = document.getElementById('zoom-fit');
  if (zoomIn) zoomIn.addEventListener('click', function () {
    zoomAbout(viewport.clientWidth / 2, viewport.clientHeight / 2, 1.4);
  });
  if (zoomOut) zoomOut.addEventListener('click', function () {
    zoomAbout(viewport.clientWidth / 2, viewport.clientHeight / 2, 1 / 1.4);
  });
  if (reset) reset.addEventListener('click', fit);

  /* --------------------------------------------------------------- start */

  buildGraticule();
  fit();
  window.addEventListener('resize', function () {
    var box = viewport.getBoundingClientRect();
    if (scale * SIZE < Math.min(box.width, box.height)) fit(); else apply();
  });
})();
