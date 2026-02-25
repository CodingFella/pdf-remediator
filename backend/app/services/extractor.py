import fitz
import pikepdf
import time
from pathlib import Path

def _collect_mcids(node):
    mcids = []
    # If it's a list, check every item
    if isinstance(node, pikepdf.Array):
        for item in node:
            mcids.extend(_collect_mcids(item))

    # If it's a dictionary, check if it's an MCR or has kids
    elif isinstance(node, pikepdf.Dictionary):
        if "/MCID" in node:
            try:
                mcids.append(int(node["/MCID"]))
            except Exception:
                pass
        elif "/S" in node:
            pass  # child structure element — its MCIDs belong to it, not to the parent
        elif "/K" in node:
            mcids.extend(_collect_mcids(node["/K"]))

    # Try treating it as a raw integer (direct MCID)
    else:
        try:
            mcids.append(int(node))
        except Exception:
            pass

    return mcids


def _collect_objrs(node):
    """Collect xref numbers from OBJR dicts in /K descendants.

    Figure elements often skip MCID entirely and point directly to an
    image XObject via {/Type: /OBJR, /Obj: <ref>}. We collect the object
    number so we can match against fitz's page.get_image_info(xrefs=True).
    """
    xrefs = []
    if isinstance(node, pikepdf.Array):
        for item in node:
            xrefs.extend(_collect_objrs(item))
    elif isinstance(node, pikepdf.Dictionary):
        obj_type = str(node.get("/Type", ""))
        if obj_type == "/OBJR" and "/Obj" in node:
            try:
                xrefs.append(node["/Obj"].objgen[0])  # object number
            except Exception:
                pass
        elif "/S" in node:
            pass  # child structure element — stop here
        elif "/K" in node:
            xrefs.extend(_collect_objrs(node["/K"]))
    return xrefs

def _walk(node, landmarks, current_page, role_map, page_lookup):
    if isinstance(node, pikepdf.Array):
        for item in node:
            _walk(item, landmarks, current_page, role_map, page_lookup)
        return

    if isinstance(node, pikepdf.Dictionary):
        if "/Pg" in node:
            current_page = page_lookup.get(node["/Pg"].objgen, current_page)

        raw_tag = str(node.get("/S", "/Unknown"))
        resolved_tag = role_map.get(raw_tag, raw_tag).replace("/", "")

        if resolved_tag == "LBody" or resolved_tag == "LI":
            mcids = _collect_mcids(node.get("/K", []))
            objrefs = _collect_objrs(node.get("/K", []))

            if mcids or objrefs:
                landmarks.append({
                    "tag": resolved_tag,
                    "page_idx": current_page,
                    "mcids": mcids,
                    "objrefs": objrefs,
                })

        # Keep walking down the tree to get nested tags (e.g., TDs inside Tables)
        if "/K" in node:
            _walk(node["/K"], landmarks, current_page, role_map, page_lookup)


def _get_mcid_origins(path) -> tuple:
    """Parse each page's content stream for MCID positions.

    Text elements: tracks text matrix (Tm/Td/TD) and records the baseline
    origin of each tagged text op, for later matching against texttrace bboxes.

    Image elements: tracks the CTM (q/Q/cm) and records the image bbox when
    a Do op fires inside an MCID block, by transforming the unit square through
    the current CTM.

    Returns:
        text_origins : {page_idx: {mcid: [(x, y_fitz), ...]}}
        image_bboxes : {page_idx: {mcid: fitz.Rect}}
        mcid_strings  : {page_idx: {mcid: str}}   — raw text for debug printing
    """
    text_origins = {}
    image_bboxes = {}
    mcid_strings = {}
    text_ops = {"Tj", "TJ", "'", '"'}

    with pikepdf.open(str(path)) as pdf:
        for page_idx, page_obj in enumerate(pdf.pages):
            page_height = float(page_obj.MediaBox[3]) if "/MediaBox" in page_obj else 792.0
            text_map = {}
            img_map = {}
            str_map: dict[int, list[str]] = {}

            mcid_stack = []
            tm = [1, 0, 0, 1, 0, 0]
            tlm = [1, 0, 0, 1, 0, 0]
            in_text = False
            ctm = [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
            ctm_stack = []

            def cur_mcid():
                for m in reversed(mcid_stack):
                    if m is not None:
                        return m
                return None

            for operands, operator in pikepdf.parse_content_stream(page_obj):
                op = str(operator)

                if op == "q":
                    ctm_stack.append(ctm[:])
                elif op == "Q":
                    if ctm_stack:
                        ctm = ctm_stack.pop()
                elif op == "cm":
                    a, b, c, d, e, f = [float(x) for x in operands]
                    # Concatenate: new_ctm = [a,b,c,d,e,f] * old_ctm
                    ctm = [
                        a*ctm[0] + b*ctm[2],
                        a*ctm[1] + b*ctm[3],
                        c*ctm[0] + d*ctm[2],
                        c*ctm[1] + d*ctm[3],
                        e*ctm[0] + f*ctm[2] + ctm[4],
                        e*ctm[1] + f*ctm[3] + ctm[5],
                    ]
                elif op == "Do":
                    active_mcid = cur_mcid()
                    if active_mcid is not None:
                        # Transform unit square corners through CTM to get image bbox
                        a, b, c, d, e, f = ctm
                        xs = [e, a+e, c+e, a+c+e]
                        ys = [f, b+f, d+f, b+d+f]
                        x0_pdf, x1_pdf = min(xs), max(xs)
                        y0_pdf, y1_pdf = min(ys), max(ys)
                        # Convert PDF coords (bottom-left origin) to fitz (top-left origin)
                        r = fitz.Rect(x0_pdf, page_height - y1_pdf, x1_pdf, page_height - y0_pdf)
                        img_map[active_mcid] = img_map[active_mcid] | r if active_mcid in img_map else r
                elif op == "BDC":
                    mcid = None
                    if len(operands) >= 2 and isinstance(operands[1], pikepdf.Dictionary):
                        v = operands[1].get("/MCID")
                        if v is not None:
                            mcid = int(v)
                    mcid_stack.append(mcid)
                elif op == "BMC":
                    mcid_stack.append(None)
                elif op == "EMC":
                    if mcid_stack:
                        mcid_stack.pop()
                elif op == "BT":
                    in_text = True
                    tm = [1, 0, 0, 1, 0, 0]
                    tlm = [1, 0, 0, 1, 0, 0]
                elif op == "ET":
                    in_text = False
                elif op == "Tm":
                    vals = [float(x) for x in operands]
                    tm = vals
                    tlm = vals[:]
                elif op in ("Td", "TD"):
                    tx, ty = float(operands[0]), float(operands[1])
                    tlm = [
                        tlm[0], tlm[1], tlm[2], tlm[3],
                        tlm[4] + tx * tlm[0] + ty * tlm[2],
                        tlm[5] + tx * tlm[1] + ty * tlm[3],
                    ]
                    tm = tlm[:]
                elif op in text_ops and in_text:
                    active_mcid = cur_mcid()
                    if active_mcid is not None:
                        x_pdf, y_pdf = tm[4], tm[5]
                        y_fitz = page_height - y_pdf
                        text_map.setdefault(active_mcid, []).append((x_pdf, y_fitz))

                        # Collect raw text strings for debug output
                        try:
                            if op == "Tj" and operands:
                                s = bytes(operands[0]).decode("latin-1", errors="replace")
                                str_map.setdefault(active_mcid, []).append(s)
                            elif op == "TJ" and operands and isinstance(operands[0], pikepdf.Array):
                                parts = []
                                for item in operands[0]:
                                    if isinstance(item, pikepdf.String):
                                        parts.append(bytes(item).decode("latin-1", errors="replace"))
                                if parts:
                                    str_map.setdefault(active_mcid, []).append("".join(parts))
                        except Exception:
                            pass

            text_origins[page_idx] = text_map
            image_bboxes[page_idx] = img_map
            mcid_strings[page_idx] = {k: "".join(v) for k, v in str_map.items()}

    return text_origins, image_bboxes, mcid_strings


def extract_landmarks(path_str: str, output_path_str: str):
    path = Path(path_str)
    if not path.exists():
        print("Error: File exited early (not found).")
        return []

    landmarks = []
    # --- 1. Extract MCIDs using pikepdf ---
    with pikepdf.open(path) as pdf:
        if "/StructTreeRoot" not in pdf.Root:
            print("Error: No StructTreeRoot found.")
            return []

        tree_root = pdf.Root["/StructTreeRoot"]
        role_map = {str(k): str(v) for k, v in tree_root.get("/RoleMap", {}).items()}
        page_lookup = {page.objgen: i for i, page in enumerate(pdf.pages)}

        print("[DEBUG] Walking the tree...")
        _walk(tree_root["/K"], landmarks, 0, role_map, page_lookup)

    if not landmarks:
        print("[DEBUG] No headings found!")
        return []

    # --- 2. Get MCID bboxes by matching tagged text op positions to texttrace ---
    #
    # This PDF renders text twice: once in an outer /Artifact block (the visible
    # rendering tracked by fitz texttrace) and again in MCID-tagged blocks (the
    # structure tree references). fitz doesn't expose MCID in texttrace, so we
    # parse the content stream to find the text matrix origin of each tagged op,
    # then find the matching texttrace entry by position.

    text_origins, image_bboxes, mcid_strings = _get_mcid_origins(path)

    doc_fitz = fitz.open(path)
    # Separate read-only doc for text queries — doc_fitz gets modified by
    # insert_text/draw_rect as we annotate, which would contaminate get_text calls.
    doc_fitz_ro = fitz.open(path)

    # Define some colors (RGB tuples) for visual clarity
    colors = {
        "H": (1, 0, 0),       # Red for Headings
        "P": (0, 0, 1),       # Blue for Paragraphs
        "Table": (0, 0.5, 0), # Dark Green for Tables
        "L": (1, 0.5, 0),     # Orange for Lists
        "Figure": (0.5, 0, 0.5) # Purple for Figures
    }
  
    count = 0 
    print("Landmark count:", len(landmarks))

    for i, lm in enumerate(landmarks):
        print(i)

    for i, lm in enumerate(landmarks):
        if any(mcid == 0 for mcid in lm["mcids"]) and len(lm["mcids"]) > 1:
            print(f"--- SKIPPING ITERATION {i} (contains MCID 0) ---")
            continue  # This jumps to the next 'lm' in landmark
        
        print("-- ITERATION", i, "---")
        
        count += 1
        page_idx = lm["page_idx"]
        page = doc_fitz[page_idx]
        trace = page.get_texttrace()

        # Collect text origins and image bboxes for this landmark's MCIDs
        origins_by_mcid = {}
        for mcid in lm["mcids"]:
            pts = text_origins.get(page_idx, {}).get(mcid, [])
            if pts:
                origins_by_mcid[mcid] = pts

        objrefs = lm.get("objrefs", [])
        print(f"\n[{lm['tag']}-{count}]  page={page_idx}  mcids={lm['mcids']}  objrefs={objrefs}")
        if not origins_by_mcid and not objrefs and not any(mcid in image_bboxes.get(page_idx, {}) for mcid in lm["mcids"]):
            known_mcids = sorted(text_origins.get(page_idx, {}).keys())
            print(f"  (no origins found — MCIDs with text_origins on this page: {known_mcids})")

        master_rect = None

        for mcid, pts in origins_by_mcid.items():
            mcid_rect = None
            for (ox, oy) in pts:
                for step in trace:
                    bbox = step.get("bbox")
                    if not bbox:
                        print("SKIPPING")
                        continue
                    x0, y0, x1, y1 = bbox
                    if x0 - 2 <= ox <= x1 + 2 and y0 - 2 <= oy <= y1 + 2:
                        r = fitz.Rect(bbox)
                        mcid_rect = r if mcid_rect is None else mcid_rect | r
                        # break
            if mcid_rect:
                text_preview = mcid_strings.get(page_idx, {}).get(mcid, "")[:60]
                print(f"  mcid={mcid} → {mcid_rect}  \"{text_preview}\"")
                master_rect = mcid_rect if master_rect is None else master_rect | mcid_rect

        # Image bbox from CTM tracking (Figure MCIDs that contain Do ops, not text)
        for mcid in lm["mcids"]:
            img_rect = image_bboxes.get(page_idx, {}).get(mcid)
            if img_rect:
                print(f"  mcid={mcid} → {img_rect}  (image/Do)  [master_rect before={master_rect}]")
                master_rect = img_rect if master_rect is None else master_rect | img_rect

        # OBJR fallback: Figure elements that reference images via xref instead of MCID
        if objrefs:
            img_xref_set = set(objrefs)
            for img in page.get_image_info(xrefs=True):
                if img.get("xref") in img_xref_set:
                    r = fitz.Rect(img["bbox"])
                    print(f"  objref xref={img['xref']} → {r}")
                    master_rect = r if master_rect is None else master_rect | r

        if master_rect:
            fitz_text = doc_fitz_ro[page_idx].get_text("text", clip=master_rect).strip()
            print(f"  fitz_text=\"{fitz_text[:80]}\"")
            print(f"  DRAW {master_rect}  ({master_rect.width:.1f} × {master_rect.height:.1f})")

            if lm["tag"] == "P" and len(fitz_text) < 3:
                print(f"  (filtered: no readable text in rect)")
                continue

            # Pick a color based on the tag name (default to gray if not specified above)
            box_color = (0.5, 0.5, 0.5)
            for key, color in colors.items():
                if lm["tag"].startswith(key):
                    box_color = color
                    break

            # Draw the rectangle
            page.draw_rect(master_rect, color=box_color, width=1.0)

            # Insert the tag text above the box
            page.insert_text(
                (master_rect.x0, master_rect.y0 - 2),
                lm["tag"] + "-" + str(count),
                color=box_color,
                fontsize=6
            )
        else:
            print(f"  (no rect drawn)")
        

    # Save the annotated document
    doc_fitz.save(output_path_str)
    doc_fitz.close()
    print(f"\n[SUCCESS] Annotated PDF saved to: {output_path_str}")

# Run the function
input_pdf = "uploads/051b2570-ee7a-49db-9447-1a698e6a3b3f.pdf"
output_pdf = "uploads/annotated_output.pdf"
extract_landmarks(input_pdf, output_pdf)