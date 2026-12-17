import React, { useCallback, useEffect, useRef, useState } from "react";
import { Maximize, Minus, Plus, Redo2, RotateCw, Search, Trash2, Undo2 } from "lucide-react";
import { api } from "../api";
import { ComponentPlacement, DesignDetail, ElectricalSchematic } from "../types";

const SHEET_WIDTH = 1280;
const SHEET_HEIGHT = 900;
const GRID_SIZE = 10;

interface PanOffset {
  x: number;
  y: number;
}

interface PlacementCommand {
  componentId: string;
  before: ComponentPlacement;
  after: ComponentPlacement;
}

interface CanvasDrag {
  kind: "pan" | "component";
  pointerX: number;
  pointerY: number;
  pan: PanOffset;
  componentId?: string;
  startX?: number;
  startY?: number;
  currentX?: number;
  currentY?: number;
}

interface SchematicEditorProps {
  svg: string;
  schematic: ElectricalSchematic;
  pageId: string;
  onPlacementChanged: (componentId: string, placement: ComponentPlacement) => Promise<void>;
  onLibraryAdd: (catalogComponentId: string, pageId: string) => Promise<DesignDetail>;
  onLibraryRemove: (componentId: string) => Promise<DesignDetail>;
}

const LIBRARY_CATEGORIES = new Set([
  "MPCB",
  "Circuit Breaker",
  "Contactor",
  "Overload Relay",
  "Disconnect Switch",
  "Terminal Block",
  "Control Device",
  "Auxiliary Contact",
  "Power Supply"
]);

export const SchematicEditor: React.FC<SchematicEditorProps> = ({
  svg,
  schematic,
  pageId,
  onPlacementChanged,
  onLibraryAdd,
  onLibraryRemove
}) => {
  const viewportRef = useRef<HTMLDivElement>(null);
  const svgHostRef = useRef<HTMLDivElement>(null);
  const drag = useRef<CanvasDrag | null>(null);
  const [zoom, setZoom] = useState(0.7);
  const [pan, setPan] = useState<PanOffset>({ x: 16, y: 16 });
  const [isDragging, setIsDragging] = useState(false);
  const [selectedComponentId, setSelectedComponentId] = useState<string | null>(null);
  const [history, setHistory] = useState<PlacementCommand[]>([]);
  const [historyIndex, setHistoryIndex] = useState(0);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("Select and move a component; edits save after each operation.");
  const [catalog, setCatalog] = useState<any>(null);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [librarySearch, setLibrarySearch] = useState("");
  const [libraryCategory, setLibraryCategory] = useState("");

  useEffect(() => {
    api.getCatalog()
      .then(setCatalog)
      .catch((error: unknown) => {
        setCatalogError(error instanceof Error ? error.message : "Unable to load component catalog.");
      });
  }, []);

  const fitToView = useCallback(() => {
    const viewport = viewportRef.current;
    if (!viewport) return;
    const scale = Math.min(
      (viewport.clientWidth - 32) / SHEET_WIDTH,
      (viewport.clientHeight - 32) / SHEET_HEIGHT
    );
    setZoom(Math.max(0.1, Math.min(1.5, scale)));
    setPan({ x: 16, y: 16 });
  }, []);

  useEffect(() => {
    const viewport = viewportRef.current;
    if (!viewport) return;

    const observer = new ResizeObserver(fitToView);
    observer.observe(viewport);
    fitToView();
    return () => observer.disconnect();
  }, [fitToView, schematic.design_id]);

  useEffect(() => {
    setHistory([]);
    setHistoryIndex(0);
    setSelectedComponentId(null);
  }, [schematic.design_id]);

  const getComponentNode = (componentId: string) =>
    Array.from(svgHostRef.current?.querySelectorAll<SVGGElement>("[data-component-id]") || [])
      .find((node) => node.dataset.componentId === componentId) || null;

  useEffect(() => {
    const selected = selectedComponentId ? getComponentNode(selectedComponentId) : null;
    if (selected) selected.style.filter = "drop-shadow(0 0 4px #2563eb)";
  }, [svg, selectedComponentId]);

  useEffect(() => {
    const viewport = viewportRef.current;
    if (!viewport) return;
    const handleWheel = (event: WheelEvent) => {
      event.preventDefault();
      setZoom((current) =>
        Math.max(0.1, Math.min(1.5, current * (event.deltaY < 0 ? 1.1 : 0.9)))
      );
    };
    viewport.addEventListener("wheel", handleWheel, { passive: false });
    return () => viewport.removeEventListener("wheel", handleWheel);
  }, []);

  const selectComponent = (componentId: string) => {
    if (selectedComponentId) {
      const previous = getComponentNode(selectedComponentId);
      if (previous) previous.style.filter = "";
    }
    setSelectedComponentId(componentId);
    const next = getComponentNode(componentId);
    if (next) next.style.filter = "drop-shadow(0 0 4px #2563eb)";
  };

  const commitPlacement = async (
    componentId: string,
    before: ComponentPlacement,
    after: ComponentPlacement,
    recordHistory: boolean
  ): Promise<boolean> => {
    setSaving(true);
    setMessage("Checking connectivity and saving placement...");
    try {
      await onPlacementChanged(componentId, after);
      if (recordHistory) {
        setHistory((current) => [...current.slice(0, historyIndex), { componentId, before, after }]);
        setHistoryIndex(historyIndex + 1);
      }
      setMessage("Saved · connected wires re-routed and validated.");
      return true;
    } catch (error) {
      if (svgHostRef.current) svgHostRef.current.innerHTML = svg;
      setMessage(`Save failed: ${error instanceof Error ? error.message : "Unknown error"}`);
      return false;
    } finally {
      setSaving(false);
    }
  };

  const onPointerDown = (event: React.PointerEvent<HTMLDivElement>) => {
    if (saving) return;
    if (event.button !== 0 && event.button !== 1) return;
    const target = event.target instanceof Element ? event.target : null;
    const componentNode = event.button === 0 ? target?.closest<SVGGElement>("[data-component-id]") : null;
    if (componentNode?.dataset.componentId) {
      const componentId = componentNode.dataset.componentId;
      const placement = schematic.placements.find((item) => item.component_id === componentId);
      if (!placement) return;
      selectComponent(componentId);
      drag.current = {
        kind: "component",
        pointerX: event.clientX,
        pointerY: event.clientY,
        pan,
        componentId,
        startX: placement.x,
        startY: placement.y,
        currentX: placement.x,
        currentY: placement.y
      };
    } else {
      drag.current = {
        kind: "pan",
        pointerX: event.clientX,
        pointerY: event.clientY,
        pan
      };
    }
    setIsDragging(true);
    event.currentTarget.setPointerCapture(event.pointerId);
    event.preventDefault();
  };

  const onPointerMove = (event: React.PointerEvent<HTMLDivElement>) => {
    const activeDrag = drag.current;
    if (!activeDrag) return;
    if (activeDrag.kind === "pan") {
      setPan({
        x: activeDrag.pan.x + event.clientX - activeDrag.pointerX,
        y: activeDrag.pan.y + event.clientY - activeDrag.pointerY
      });
      return;
    }

    const x = Math.round(((activeDrag.startX ?? 0) + (event.clientX - activeDrag.pointerX) / zoom) / GRID_SIZE) * GRID_SIZE;
    const y = Math.round(((activeDrag.startY ?? 0) + (event.clientY - activeDrag.pointerY) / zoom) / GRID_SIZE) * GRID_SIZE;
    activeDrag.currentX = x;
    activeDrag.currentY = y;
    if (activeDrag.componentId) {
      getComponentNode(activeDrag.componentId)?.setAttribute("transform", `translate(${x} ${y})`);
    }
  };

  const onPointerUp = async () => {
    const activeDrag = drag.current;
    drag.current = null;
    setIsDragging(false);
    if (activeDrag?.kind !== "component" || !activeDrag.componentId) return;
    const before = schematic.placements.find(
      (item) => item.component_id === activeDrag.componentId
    );
    if (!before || (activeDrag.currentX === before.x && activeDrag.currentY === before.y)) return;
    await commitPlacement(
      activeDrag.componentId,
      before,
      { ...before, x: activeDrag.currentX ?? before.x, y: activeDrag.currentY ?? before.y },
      true
    );
  };

  const startPan = (event: React.PointerEvent<HTMLDivElement>) => {
    onPointerDown(event);
  };

  const cancelDrag = () => {
    if (drag.current?.kind === "component" && svgHostRef.current) {
      svgHostRef.current.innerHTML = svg;
    }
    drag.current = null;
    setIsDragging(false);
  };

  const rotateSelected = async () => {
    if (!selectedComponentId) return;
    const placement = schematic.placements.find(
      (item) => item.component_id === selectedComponentId
    );
    if (!placement) return;
    const after = { ...placement, rotation_degrees: (placement.rotation_degrees + 90) % 360 };
    await commitPlacement(selectedComponentId, placement, after, true);
  };

  const undo = async () => {
    if (historyIndex === 0) return;
    const command = history[historyIndex - 1];
    if (await commitPlacement(command.componentId, command.after, command.before, false)) {
      setHistoryIndex((index) => Math.max(0, index - 1));
    }
  };

  const redo = async () => {
    if (historyIndex >= history.length) return;
    const command = history[historyIndex];
    if (await commitPlacement(command.componentId, command.before, command.after, false)) {
      setHistoryIndex((index) => Math.min(history.length, index + 1));
    }
  };

  const addLibraryComponent = async (item: any) => {
    setSaving(true);
    setCatalogError(null);
    try {
      const updated = await onLibraryAdd(item.id, pageId);
      const added = [...(updated.layout?.electrical_schematic.components || [])]
        .reverse()
        .find((component) => component.id.startsWith("LIB-"));
      if (added) setSelectedComponentId(added.id);
      setMessage(`${item.model} added as an unconnected draft symbol. Place and wire it before engineering approval.`);
    } catch (error) {
      setCatalogError(error instanceof Error ? error.message : "Unable to add catalog component.");
    } finally {
      setSaving(false);
    }
  };

  const removeSelectedLibraryComponent = async () => {
    if (!selectedComponentId?.startsWith("LIB-")) return;
    setSaving(true);
    try {
      await onLibraryRemove(selectedComponentId);
      setSelectedComponentId(null);
      setMessage("Draft library symbol removed.");
    } catch (error) {
      setMessage(`Remove failed: ${error instanceof Error ? error.message : "Unknown error"}`);
    } finally {
      setSaving(false);
    }
  };

  const changeZoom = (factor: number) => {
    setZoom((current) => Math.max(0.1, Math.min(1.5, current * factor)));
  };

  const selectedComponent = schematic.components.find(
    (component) => component.id === selectedComponentId
  );
  const selectedPlacement = schematic.placements.find(
    (placement) => placement.component_id === selectedComponentId
  );
  const visibleCatalogItems = (catalog?.components || []).filter((item: any) => {
    const matchesCategory = !libraryCategory || item.category === libraryCategory;
    const query = librarySearch.trim().toLowerCase();
    const matchesSearch = !query || [item.model, item.manufacturer, item.description, item.category]
      .some((value) => String(value || "").toLowerCase().includes(query));
    return LIBRARY_CATEGORIES.has(item.category) && matchesCategory && matchesSearch;
  });

  return (
    <div
      className="schematic-editor-container overflow-hidden rounded-xl border border-slate-800 bg-slate-950 shadow-xl"
      style={{ containerType: "inline-size", containerName: "schematicEditor" }}
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-700 bg-slate-900 px-4 py-3">
        <div>
          <div className="text-[10px] font-semibold uppercase tracking-[0.18em] text-blue-300">VoltForge · Electrical CAD</div>
          <div className="text-sm font-bold text-white">Schematic editor <span className="font-normal text-slate-400">/ {pageId === "control" ? "Control circuit" : "Power circuit"}</span></div>
        </div>
        <div className="flex flex-wrap gap-1">
          <button
            type="button"
            title="Rotate selected component 90 degrees"
            disabled={!selectedComponentId || saving}
            onClick={rotateSelected}
            className="flex items-center gap-1 rounded border border-slate-600 bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-slate-100 hover:bg-slate-700 disabled:opacity-40"
          >
            <RotateCw size={14} /> Rotate 90°
          </button>
          <button
            type="button"
            title="Undo last placement edit"
            aria-label="Undo"
            disabled={historyIndex === 0 || saving}
            onClick={undo}
            className="rounded border border-slate-600 bg-slate-800 p-1.5 text-slate-100 hover:bg-slate-700 disabled:opacity-40"
          >
            <Undo2 size={15} />
          </button>
          <button
            type="button"
            title="Redo placement edit"
            aria-label="Redo"
            disabled={historyIndex >= history.length || saving}
            onClick={redo}
            className="rounded border border-slate-600 bg-slate-800 p-1.5 text-slate-100 hover:bg-slate-700 disabled:opacity-40"
          >
            <Redo2 size={15} />
          </button>
        </div>
        <span className="max-w-[520px] text-right text-[11px] text-slate-300">{message}</span>
      </div>

      <div className="schematic-editor-layout grid grid-cols-1 gap-3 bg-slate-800 p-3">
        <aside className="schematic-library flex h-[360px] min-h-0 flex-col overflow-hidden rounded-lg border border-slate-700 bg-slate-900 text-slate-100">
          <div className="border-b border-slate-700 p-3">
            <div className="text-xs font-bold uppercase tracking-wide">Catalog symbol library</div>
            <div className="mt-1 text-[10px] text-slate-400">
              Catalog {catalog?.catalog_version || "loading"} · add to {pageId === "control" ? "control" : "power"} sheet
            </div>
            <label className="mt-3 flex items-center gap-2 rounded border border-slate-700 bg-slate-950 px-2 py-1.5">
              <Search size={14} className="text-slate-400" />
              <input
                value={librarySearch}
                onChange={(event) => setLibrarySearch(event.target.value)}
                placeholder="Search parts or category"
                aria-label="Search component catalog"
                className="min-w-0 flex-1 bg-transparent text-xs text-white outline-none placeholder:text-slate-500"
              />
            </label>
            <select
              value={libraryCategory}
              onChange={(event) => setLibraryCategory(event.target.value)}
              aria-label="Filter catalog category"
              className="mt-2 w-full rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-xs text-white"
            >
              <option value="">All symbol categories</option>
              {[...LIBRARY_CATEGORIES].sort().map((category) => <option key={category}>{category}</option>)}
            </select>
          </div>
          {catalogError && <div role="alert" className="m-2 rounded bg-red-950 p-2 text-[11px] text-red-200">{catalogError}</div>}
          <div className="flex-1 space-y-2 overflow-y-auto p-2">
            {visibleCatalogItems.map((item: any) => (
              <div key={item.id} className="rounded border border-slate-700 bg-slate-800 p-2.5">
                <div className="text-[10px] font-semibold uppercase text-blue-300">{item.category}</div>
                <div className="mt-0.5 text-xs font-bold text-white">{item.model}</div>
                <div className="text-[10px] text-slate-400">{item.manufacturer}</div>
                <div className="mt-1 line-clamp-2 text-[10px] text-slate-400">{item.description}</div>
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void addLibraryComponent(item)}
                  className="mt-2 flex w-full items-center justify-center gap-1 rounded border border-blue-500/60 bg-blue-600/20 px-2 py-1.5 text-[10px] font-semibold text-blue-100 hover:bg-blue-600/40 disabled:opacity-40"
                >
                  <Plus size={12} /> Add draft symbol
                </button>
              </div>
            ))}
            {!catalogError && !catalog && <div className="p-3 text-xs text-slate-400">Loading catalog...</div>}
            {catalog && visibleCatalogItems.length === 0 && <div className="p-3 text-xs text-slate-400">No matching symbol components.</div>}
          </div>
          <div className="border-t border-slate-700 p-2 text-[10px] text-amber-200">
            Added symbols are unconnected drafts. They do not change calculations or protection checks.
          </div>
        </aside>

        <div
          ref={viewportRef}
          className="relative h-[620px] w-full touch-none overflow-hidden rounded-lg border border-slate-600 bg-[#101827]"
          onPointerDown={startPan}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={cancelDrag}
          style={{ cursor: isDragging ? "grabbing" : "default" }}
          aria-label="Electrical schematic editor canvas"
        >
          <div           className="absolute right-3 top-3 z-10 flex overflow-hidden rounded-md border border-slate-300 bg-white shadow-lg">
            <button
              type="button"
              title="Zoom out"
              aria-label="Zoom out"
              onPointerDown={(event) => event.stopPropagation()}
              onClick={() => changeZoom(0.85)}
              className="border-r border-slate-200 p-2 text-slate-700 hover:bg-slate-100"
            >
              <Minus size={16} />
            </button>
            <button
              type="button"
              title="Zoom in"
              aria-label="Zoom in"
              onPointerDown={(event) => event.stopPropagation()}
              onClick={() => changeZoom(1.15)}
              className="border-r border-slate-200 p-2 text-slate-700 hover:bg-slate-100"
            >
              <Plus size={16} />
            </button>
            <button
              type="button"
              title="Fit schematic to view"
              aria-label="Fit schematic to view"
              onPointerDown={(event) => event.stopPropagation()}
              onClick={fitToView}
              className="p-2 text-slate-700 hover:bg-slate-100"
            >
              <Maximize size={16} />
            </button>
          </div>
          <div
            className="absolute left-0 top-0 select-none"
            style={{
              width: SHEET_WIDTH,
              height: SHEET_HEIGHT,
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
              transformOrigin: "top left",
              willChange: "transform"
            }}
          >
            <div
              ref={svgHostRef}
              className="[&_g[data-component-id]]:cursor-move"
              dangerouslySetInnerHTML={{ __html: svg }}
            />
          </div>
        </div>

        <aside className="schematic-properties rounded-lg border border-slate-700 bg-white p-3 text-xs">
          <div className="mb-3 flex items-center justify-between">
            <h4 className="font-bold text-slate-900">Properties inspector</h4>
            {selectedComponentId?.startsWith("LIB-") && (
              <button
                type="button"
                title="Remove draft library symbol"
                aria-label="Remove selected draft symbol"
                disabled={saving}
                onClick={() => void removeSelectedLibraryComponent()}
                className="rounded border border-red-200 p-1 text-red-700 hover:bg-red-50 disabled:opacity-40"
              >
                <Trash2 size={14} />
              </button>
            )}
          </div>
          {!selectedComponent || !selectedPlacement ? (
            <p className="text-slate-500">Select a symbol on the drawing to inspect it.</p>
          ) : (
            <dl className="space-y-2">
              <div>
                <dt className="text-slate-500">Device tag</dt>
                <dd className="font-semibold text-slate-900">{selectedComponent.device_tag}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Component ID</dt>
                <dd className="font-mono text-slate-800">{selectedComponent.id}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Symbol</dt>
                <dd className="font-mono text-slate-800">{selectedComponent.symbol_id}</dd>
              </div>
              <div>
                <dt className="text-slate-500">Placement / rotation</dt>
                <dd className="text-slate-800">
                  {selectedPlacement.x}, {selectedPlacement.y} / {selectedPlacement.rotation_degrees}°
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Terminals</dt>
                <dd className="text-slate-800">
                  {selectedComponent.terminals.map((terminal) => terminal.label).join(", ")}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Catalog data</dt>
                <dd className="text-amber-800">
                  {selectedComponent.part_number || "Unverified / unavailable"}
                </dd>
              </div>
              {selectedComponentId?.startsWith("LIB-") && (
                <div className="rounded border border-amber-200 bg-amber-50 p-2 text-amber-900">
                  Draft library item · not electrically connected · not included in engineering calculations.
                </div>
              )}
              <p className="border-t border-slate-200 pt-2 text-slate-500">
                Drag to move on the 10-unit grid. Net terminal references remain unchanged.
              </p>
            </dl>
          )}
        </aside>
      </div>
      <div className="flex flex-wrap justify-between gap-2 border-t border-slate-700 bg-slate-900 px-4 py-2 text-[10px] text-slate-300">
        <span>Sheet {pageId} · drag to move · canvas drag to pan · wheel to zoom · 10-unit snap</span>
        <span>{schematic.components.length} devices · {schematic.nets.length} nets · {Math.round(zoom * 100)}%</span>
      </div>
    </div>
  );
};
