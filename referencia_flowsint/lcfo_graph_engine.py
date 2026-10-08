"""
LCFO Vector Graph Engine (Fase 2)
Motor de Renderização Vetorial em Canvas 2D com LOD, Culling Afim e Curvatura Simétrica.
Inspirado na arquitetura ForceGraph2D do Flowsint.
"""

import json
from typing import List, Dict, Any
import streamlit.components.v1 as components


def render_flowsint_graph(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    selected_node_id: str = None,
    height: int = 620
):
    """
    Renderiza o grafo vetorial de alta performance em Canvas 2D
    diretamente na interface da LCFO via iframe isolado.
    """
    payload_json = json.dumps({
        "nodes": nodes,
        "links": edges,
        "selectedNodeId": selected_node_id
    })

    graph_html = f"""
    <!DOCTYPE html>
    <html lang="pt-br">
    <head>
      <meta charset="utf-8">
      <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body, html {{
          width: 100%;
          height: 100%;
          overflow: hidden;
          background-color: #161616;
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          user-select: none;
        }}
        #graph-container {{
          width: 100%;
          height: 100%;
          position: relative;
        }}
        /* Grelha pontilhada de fundo */
        .dot-background {{
          position: absolute;
          inset: 0;
          pointer-events: none;
          background-image: radial-gradient(rgba(255, 255, 255, 0.12) 1px, transparent 1px);
          background-size: 24px 24px;
          z-index: 1;
        }}
        canvas#viewport {{
          position: absolute;
          inset: 0;
          z-index: 2;
          cursor: grab;
        }}
        canvas#viewport:active {{
          cursor: grabbing;
        }}
        /* Minimapa flutuante */
        #minimap-card {{
          position: absolute;
          bottom: 16px;
          right: 16px;
          width: 170px;
          height: 110px;
          background: rgba(31, 31, 31, 0.85);
          backdrop-filter: blur(8px);
          border: 1px solid rgba(255, 255, 255, 0.1);
          border-radius: 8px;
          z-index: 10;
          overflow: hidden;
          box-shadow: 0 4px 20px rgba(0,0,0,0.5);
        }}
        canvas#minimap {{
          width: 100%;
          height: 100%;
        }}
        /* Docks de controle flutuante */
        .floating-controls {{
          position: absolute;
          bottom: 16px;
          left: 16px;
          background: rgba(31, 31, 31, 0.85);
          backdrop-filter: blur(8px);
          border: 1px solid rgba(255, 255, 255, 0.1);
          border-radius: 8px;
          padding: 4px;
          display: flex;
          gap: 4px;
          z-index: 10;
        }}
        .control-btn {{
          background: transparent;
          border: none;
          color: #ededed;
          width: 28px;
          height: 28px;
          border-radius: 4px;
          cursor: pointer;
          display: flex;
          align-items: center;
          justify-content: center;
          font-size: 14px;
          transition: background 0.15s;
        }}
        .control-btn:hover {{
          background: rgba(255, 255, 255, 0.1);
        }}
        #inspector-badge {{
          position: absolute;
          top: 16px;
          left: 16px;
          background: rgba(31, 31, 31, 0.85);
          backdrop-filter: blur(8px);
          border: 1px solid rgba(255, 255, 255, 0.1);
          border-radius: 6px;
          padding: 6px 12px;
          color: #aaa;
          font-size: 11px;
          font-family: monospace;
          z-index: 10;
          display: flex;
          gap: 8px;
          align-items: center;
        }}
      </style>
      <script src="https://unpkg.com/d3-force@3"></script>
    </head>
    <body>
      <div id="graph-container">
        <div class="dot-background"></div>
        <canvas id="viewport"></canvas>

        <div id="inspector-badge">
          <span style="color: #ff7300; font-weight: 700;">LCFO ENGINE</span>
          <span id="scale-indicator">LOD: Full</span>
          <span id="nodes-count">Nós: 0</span>
        </div>

        <div class="floating-controls">
          <button class="control-btn" id="btn-zoom-in" title="Zoom In">+</button>
          <button class="control-btn" id="btn-zoom-out" title="Zoom Out">−</button>
          <button class="control-btn" id="btn-fit" title="Enquadrar">⤢</button>
          <button class="control-btn" id="btn-reheat" title="Recalcular Forças">⚡</button>
        </div>

        <div id="minimap-card">
          <canvas id="minimap"></canvas>
        </div>
      </div>

      <script>
        const DATA = {payload_json};

        // --- CONSTANTES DO FLOWSINT (constants.ts) ---
        const CONSTANTS = {{
          ZOOM_NODE_DETAIL_THRESHOLD: 2.0,
          ZOOMED_OUT_SIZE_MULTIPLIER: 2.5,
          MIN_ZOOM: 0.1,
          MAX_ZOOM: 8.0,
          MARGIN_CULLING: 80
        }};

        const GRAPH_COLORS = {{
          LINK_DEFAULT: 'rgba(128, 128, 128, 0.45)',
          LINK_HIGHLIGHTED: 'rgba(255, 115, 0, 0.9)',
          LINK_LABEL: 'rgba(180, 180, 180, 0.8)',
          NODE_HIGHLIGHT: 'rgba(255, 115, 0, 0.35)',
          TEXT_LIGHT: '#ededed',
          MOCK_LABEL: 'rgba(255, 255, 255, 0.2)'
        }};

        // --- PREPARAÇÃO DE DADOS & ARESTAS PARALELAS (graph-data-transformer.ts) ---
        const edgeGroups = new Map();
        DATA.links.forEach(link => {{
          const key = link.source < link.target 
            ? `${{link.source}}-${{link.target}}` 
            : `${{link.target}}-${{link.source}}`;
          if (!edgeGroups.has(key)) edgeGroups.set(key, []);
          edgeGroups.get(key).push(link);
        }});

        DATA.links.forEach(link => {{
          const key = link.source < link.target 
            ? `${{link.source}}-${{link.target}}` 
            : `${{link.target}}-${{link.source}}`;
          const group = edgeGroups.get(key);
          const index = group.indexOf(link);
          const size = group.length;
          // Curvatura simétrica exata do Flowsint
          link.curvature = size > 1 ? (index - (size - 1) / 2) * 0.25 : 0;
        }});

        // Mapeamento de nós e bônus de vizinhança
        const nodesMap = new Map();
        DATA.nodes.forEach(n => {{
          n.degree = 0;
          nodesMap.set(n.id, n);
        }});
        DATA.links.forEach(l => {{
          if (nodesMap.has(l.source)) nodesMap.get(l.source).degree++;
          if (nodesMap.has(l.target)) nodesMap.get(l.target).degree++;
        }});

        // --- MOTOR DE CÂMERA & VIEWPORT ---
        const container = document.getElementById('graph-container');
        const canvas = document.getElementById('viewport');
        const ctx = canvas.getContext('2d');
        const miniCanvas = document.getElementById('minimap');
        const miniCtx = miniCanvas.getContext('2d');

        let width = container.clientWidth;
        let height = container.clientHeight;
        let transform = {{ x: width / 2, y: height / 2, k: 1.1 }};

        function resize() {{
          width = container.clientWidth;
          height = container.clientHeight;
          canvas.width = width;
          canvas.height = height;
          miniCanvas.width = 170;
          miniCanvas.height = 110;
        }}
        resize();
        window.addEventListener('resize', resize);

        // --- SIMULAÇÃO DE FORÇAS D3 ---
        const simulation = d3.forceSimulation(DATA.nodes)
          .force('link', d3.forceLink(DATA.links).id(d => d.id).distance(55).strength(0.8))
          .force('charge', d3.forceManyBody().strength(-180))
          .force('collision', d3.forceCollide().radius(d => calculateNodeSize(d, true) + 8))
          .force('center', d3.forceCenter(0, 0))
          .alphaDecay(0.04);

        // --- CÁLCULO DE TAMANHO COM BÔNUS DE CENTRALIDADE (utils.ts) ---
        function calculateNodeSize(node, shouldRenderDetails) {{
          const base = 7;
          const neighborBonus = Math.min(node.degree / 4, 8) * 1.3;
          const finalSize = base + neighborBonus;
          return shouldRenderDetails ? finalSize : finalSize * 0.8;
        }}

        // --- TESTE DE CULLING COM MATRIZ AFIM (render-context.ts) ---
        function isInViewport(x, y, radius) {{
          const screenX = x * transform.k + transform.x;
          const screenY = y * transform.k + transform.y;
          const margin = CONSTANTS.MARGIN_CULLING;
          return (
            screenX >= -margin &&
            screenX <= width + margin &&
            screenY >= -margin &&
            screenY <= height + margin
          );
        }}

        // --- RENDERIZAÇÃO DO GRAFO (Canvas 2D) ---
        let hoveredNode = null;
        let selectedNodeId = DATA.selectedNodeId;

        function drawLink(link, shouldRenderDetails) {{
          const source = link.source;
          const target = link.target;
          if (!source.x || !target.x) return;

          const isHighlighted = (hoveredNode && (hoveredNode.id === source.id || hoveredNode.id === target.id)) ||
                                (selectedNodeId && (selectedNodeId === source.id || selectedNodeId === target.id));

          ctx.save();
          ctx.beginPath();
          ctx.strokeStyle = isHighlighted ? GRAPH_COLORS.LINK_HIGHLIGHTED : GRAPH_COLORS.LINK_DEFAULT;
          ctx.lineWidth = isHighlighted ? 2.0 / transform.k : 1.0 / transform.k;

          if (link.curvature === 0) {{
            ctx.moveTo(source.x, source.y);
            ctx.lineTo(target.x, target.y);
          }} else {{
            // Cálculo de arco quadrático para arestas paralelas
            const dx = target.x - source.x;
            const dy = target.y - source.y;
            const cx = (source.x + target.x) / 2 - dy * link.curvature;
            const cy = (source.y + target.y) / 2 + dx * link.curvature;
            ctx.moveTo(source.x, source.y);
            ctx.quadraticCurveTo(cx, cy, target.x, target.y);
          }}
          ctx.stroke();

          // Rótulo da aresta desenhado apenas em zoom favorável
          if (shouldRenderDetails && link.label && transform.k > 1.2) {{
            const midX = link.curvature === 0 ? (source.x + target.x) / 2 : (source.x + 2 * ((source.x + target.x) / 2 - (target.y - source.y) * link.curvature) + target.x) / 4;
            const midY = link.curvature === 0 ? (source.y + target.y) / 2 : (source.y + 2 * ((source.y + target.y) / 2 + (target.x - source.x) * link.curvature) + target.y) / 4;
            
            ctx.font = `${{Math.max(3.5, 9 / transform.k)}}px sans-serif`;
            ctx.fillStyle = GRAPH_COLORS.LINK_LABEL;
            ctx.textAlign = 'center';
            ctx.fillText(link.label, midX, midY - 2);
          }}
          ctx.restore();
        }}

        function drawNode(node, shouldRenderDetails) {{
          if (!isInViewport(node.x, node.y, 20)) return;

          const size = calculateNodeSize(node, shouldRenderDetails);
          const isSelected = node.id === selectedNodeId;
          const isHovered = hoveredNode && hoveredNode.id === node.id;
          const isFocus = isSelected || isHovered;

          ctx.save();

          // 1. Halo de Destaque
          if (isFocus) {{
            ctx.beginPath();
            ctx.arc(node.x, node.y, size + (5 / transform.k), 0, 2 * Math.PI);
            ctx.fillStyle = GRAPH_COLORS.NODE_HIGHLIGHT;
            ctx.fill();
          }}

          // 2. Preenchimento e Borda do Nó
          ctx.beginPath();
          ctx.arc(node.x, node.y, size, 0, 2 * Math.PI);
          ctx.fillStyle = node.color || '#4C8EDA';
          ctx.fill();
          ctx.strokeStyle = isFocus ? '#ff7300' : 'rgba(255, 255, 255, 0.2)';
          ctx.lineWidth = Math.max(0.5, 1.2 / transform.k);
          ctx.stroke();

          // 3. LOD: Mock Label vs Full Label (node-renderer.ts)
          if (!shouldRenderDetails) {{
            // Zoom afastado: Barra arredondada rápida (15x3px)
            const mockW = 14;
            const mockH = 3;
            ctx.beginPath();
            ctx.roundRect(node.x - mockW / 2, node.y + size + 2, mockW, mockH, 1.5);
            ctx.fillStyle = GRAPH_COLORS.MOCK_LABEL;
            ctx.fill();
          }} else {{
            // Zoom aproximado: Pílula de texto completa e legível
            const label = node.label || node.id;
            const fontSize = Math.max(4, 11 / transform.k);
            ctx.font = `500 ${{fontSize}}px sans-serif`;
            const textWidth = ctx.measureText(label).width;
            const padX = 4 / transform.k;
            const padY = 2 / transform.k;
            const bgW = textWidth + padX * 2;
            const bgH = fontSize + padY * 2;
            const bgY = node.y + size + 3;

            ctx.beginPath();
            ctx.roundRect(node.x - bgW / 2, bgY, bgW, bgH, 3);
            ctx.fillStyle = isFocus ? 'rgba(31, 31, 31, 0.95)' : 'rgba(22, 22, 22, 0.75)';
            ctx.fill();
            ctx.strokeStyle = isFocus ? 'rgba(255, 115, 0, 0.5)' : 'rgba(255, 255, 255, 0.1)';
            ctx.lineWidth = 0.5 / transform.k;
            ctx.stroke();

            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillStyle = GRAPH_COLORS.TEXT_LIGHT;
            ctx.fillText(label, node.x, bgY + bgH / 2);
          }}

          ctx.restore();
        }}

        function drawMinimap() {{
          miniCtx.clearRect(0, 0, 170, 110);
          if (!DATA.nodes.length) return;

          // Bounding box do grafo
          let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
          DATA.nodes.forEach(n => {{
            if (n.x < minX) minX = n.x;
            if (n.x > maxX) maxX = n.x;
            if (n.y < minY) minY = n.y;
            if (n.y > maxY) maxY = n.y;
          }});

          const padding = 60;
          minX -= padding; maxX += padding;
          minY -= padding; maxY += padding;

          const scaleX = 170 / (maxX - minX || 1);
          const scaleY = 110 / (maxY - minY || 1);
          const mScale = Math.min(scaleX, scaleY);

          // Desenhar pontos no minimapa
          DATA.nodes.forEach(n => {{
            const mx = (n.x - minX) * mScale;
            const my = (n.y - minY) * mScale;
            miniCtx.beginPath();
            miniCtx.arc(mx, my, 2, 0, 2 * Math.PI);
            miniCtx.fillStyle = n.color || '#4C8EDA';
            miniCtx.fill();
          }});

          // Retângulo frustum da câmera (laranja do Flowsint)
          const camLeft = (-transform.x / transform.k - minX) * mScale;
          const camTop = (-transform.y / transform.k - minY) * mScale;
          const camW = (width / transform.k) * mScale;
          const camH = (height / transform.k) * mScale;

          miniCtx.save();
          miniCtx.strokeStyle = 'rgba(255, 115, 0, 0.8)';
          miniCtx.fillStyle = 'rgba(255, 115, 0, 0.12)';
          miniCtx.lineWidth = 1.5;
          miniCtx.fillRect(camLeft, camTop, camW, camH);
          miniCtx.strokeRect(camLeft, camTop, camW, camH);
          miniCtx.restore();
        }}

        function render() {{
          ctx.clearRect(0, 0, width, height);

          ctx.save();
          ctx.translate(transform.x, transform.y);
          ctx.scale(transform.k, transform.k);

          const shouldRenderDetails = transform.k > CONSTANTS.ZOOM_NODE_DETAIL_THRESHOLD;

          // 1. Arestas
          DATA.links.forEach(l => drawLink(l, shouldRenderDetails));
          // 2. Nós
          DATA.nodes.forEach(n => drawNode(n, shouldRenderDetails));

          ctx.restore();

          drawMinimap();

          // Atualizar indicador
          document.getElementById('scale-indicator').textContent = 
            shouldRenderDetails ? `Zoom: ${{transform.k.toFixed(1)}}x (Detalhe)` : `Zoom: ${{transform.k.toFixed(1)}}x (LOD Ativo)`;
        }}

        simulation.on('tick', render);
        document.getElementById('nodes-count').textContent = `Nós: ${{DATA.nodes.length}}`;

        // --- INTERAÇÕES DO MOUSE: PAN, ZOOM & DRAG ---
        let isDragging = false;
        let isPanning = false;
        let dragNode = null;
        let startX, startY;

        function findNodeAt(screenX, screenY) {{
          const worldX = (screenX - transform.x) / transform.k;
          const worldY = (screenY - transform.y) / transform.k;
          for (let i = DATA.nodes.length - 1; i >= 0; i--) {{
            const n = DATA.nodes[i];
            const size = calculateNodeSize(n, true);
            const dist = Math.hypot(n.x - worldX, n.y - worldY);
            if (dist <= size + 4) return n;
          }}
          return null;
        }}

        canvas.addEventListener('mousedown', e => {{
          const node = findNodeAt(e.clientX, e.clientY);
          if (node) {{
            isDragging = true;
            dragNode = node;
            node.fx = node.x;
            node.fy = node.y;
            selectedNodeId = node.id;
          }} else {{
            isPanning = true;
            startX = e.clientX - transform.x;
            startY = e.clientY - transform.y;
          }}
        }});

        window.addEventListener('mousemove', e => {{
          if (isDragging && dragNode) {{
            dragNode.fx = (e.clientX - transform.x) / transform.k;
            dragNode.fy = (e.clientY - transform.y) / transform.k;
            simulation.alpha(0.3).restart();
          }} else if (isPanning) {{
            transform.x = e.clientX - startX;
            transform.y = e.clientY - startY;
            render();
          }} else {{
            const node = findNodeAt(e.clientX, e.clientY);
            if (node !== hoveredNode) {{
              hoveredNode = node;
              render();
            }}
          }}
        }});

        window.addEventListener('mouseup', () => {{
          if (isDragging && dragNode) {{
            // Congela posição pós-drag conforme padrão Flowsint
            dragNode.fx = dragNode.x;
            dragNode.fy = dragNode.y;
            dragNode = null;
            isDragging = false;
          }}
          isPanning = false;
        }});

        canvas.addEventListener('wheel', e => {{
          e.preventDefault();
          const zoomFactor = e.deltaY < 0 ? 1.15 : 0.88;
          const newK = Math.max(CONSTANTS.MIN_ZOOM, Math.min(CONSTANTS.MAX_ZOOM, transform.k * zoomFactor));

          const mouseX = e.clientX;
          const mouseY = e.clientY;
          transform.x = mouseX - (mouseX - transform.x) * (newK / transform.k);
          transform.y = mouseY - (mouseY - transform.y) * (newK / transform.k);
          transform.k = newK;
          render();
        }}, {{ passive: false }});

        // Controles auxiliares
        document.getElementById('btn-zoom-in').onclick = () => {{
          transform.k = Math.min(CONSTANTS.MAX_ZOOM, transform.k * 1.3);
          render();
        }};
        document.getElementById('btn-zoom-out').onclick = () => {{
          transform.k = Math.max(CONSTANTS.MIN_ZOOM, transform.k * 0.7);
          render();
        }};
        document.getElementById('btn-fit').onclick = () => {{
          transform = {{ x: width / 2, y: height / 2, k: 1.1 }};
          render();
        }};
        document.getElementById('btn-reheat').onclick = () => {{
          DATA.nodes.forEach(n => {{ n.fx = null; n.fy = null; }});
          simulation.alpha(0.8).restart();
        }};
      </script>
    </body>
    </html>
    """

    components.html(graph_html, height=height, scrolling=False)