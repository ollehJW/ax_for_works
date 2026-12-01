import hashlib
import json
import subprocess
import sys
from pathlib import Path

from lxml import etree

from .storage import AC, RI, fragment, validate_storage


def formula_name(latex):
    return 'math-' + hashlib.sha256(latex.encode()).hexdigest()[:24] + '.png'


def spacer(node):
    return (node is not None and node.tag == 'p' and not ''.join(node.itertext()).strip()
            and all(child.tag == 'br' for child in node))


OBJECT_TAGS = {'table', 'blockquote', 'pre', f'{{{AC}}}structured-macro', f'{{{AC}}}image'}


def standalone_object(node):
    if node.tag != 'p':
        return node.tag in OBJECT_TAGS
    if (node.text or '').strip() or not len(node):
        return False
    return all(child.tag in OBJECT_TAGS or child.tag in {'code', 'br'} for child in node) and all(
        not (child.tail or '').strip() for child in node
    )


def is_formula_block(node):
    if node.tag == 'p' and len(node) == 1 and standalone_object(node):
        node = node[0]
    if node.tag == 'code':
        return (node.text or '').startswith('latex:')
    if node.tag == f'{{{AC}}}image':
        attachment = node.find(f'{{{RI}}}attachment')
        return attachment is not None and attachment.get(f'{{{RI}}}filename', '').startswith('math-')
    return False


def space_blocks(root, keep_existing_gaps):
    # Normalize document-level spacing, including gaps left by older drafts.
    if not keep_existing_gaps:
        for line_break in list(root.iter('br')):
            previous = line_break.getprevious()
            if (previous is not None and previous.tag == 'br' and not (previous.tail or '').strip()
                    and not any(parent.tag in {'pre', 'code'} for parent in line_break.iterancestors())):
                previous.tail = line_break.tail
                line_break.getparent().remove(line_break)
        for node in list(root):
            if spacer(node) and not (node.tail or '').strip():
                root.remove(node)
    for node in root:
        previous = node.getprevious()
        if previous is None or spacer(previous) or spacer(node):
            continue
        starts_prose = node.tag == 'p' and not standalone_object(node) and ''.join(node.itertext()).strip()
        if starts_prose and ''.join(node.itertext()).lstrip().startswith('기호 설명:') and is_formula_block(previous):
            continue
        after_object = standalone_object(previous) and (starts_prose or standalone_object(node))
        if node.tag in {'h1', 'h2'} or after_object:
            node.addprevious(etree.fromstring(b'<p><br/></p>'))


def prepare_layout(storage, image_names, *, normalize_spacing=True, keep_existing_gaps=False, bold_chapters=False):
    root = validate_storage(storage, image_names)
    if bold_chapters:
        for heading in root.iter('h2'):
            if not ''.join(heading.itertext()).strip():
                continue
            # A chapter is a single bold run, retaining any inline math or emphasis.
            etree.strip_tags(heading, 'strong', 'b')
            bold = etree.Element('strong')
            bold.text, heading.text = heading.text, None
            bold.extend(list(heading))
            heading.append(bold)
    if normalize_spacing:
        space_blocks(root, keep_existing_gaps)

    targets = []
    existing = set()
    for node in root.iterdescendants():
        if node.tag == 'code' and not len(node) and (node.text or '').startswith('latex:'):
            latex = node.text[6:].strip()
        elif node.tag == f'{{{AC}}}image' and node.get(f'{{{AC}}}alt') is not None:
            latex = node.get(f'{{{AC}}}alt').strip()
            if formula_name(latex) == node[0].get(f'{{{RI}}}filename'):
                existing.add(latex)
                continue
        else:
            continue
        targets.append((node, latex))

    expressions = list(dict.fromkeys(latex for _, latex in targets
                                     if 0 < len(latex) <= 1500 and latex not in existing))
    expressions = expressions[:max(0, 32 - len(existing))]
    rendered = {}
    if expressions:
        try:
            worker = subprocess.run([sys.executable, '-m', 'backend.authoring.formula_worker'],
                                    cwd=Path(__file__).resolve().parents[2], input=json.dumps(expressions),
                                    capture_output=True, text=True, timeout=10)
            if worker.returncode == 0:
                rendered = json.loads(worker.stdout)
        except subprocess.TimeoutExpired:
            pass

    assets = {}
    for node, latex in targets:
        name = formula_name(latex)
        node.clear(keep_tail=True)
        if latex in rendered or latex in existing:
            node.tag = f'{{{AC}}}image'
            node.set(f'{{{AC}}}alt', latex)
            etree.SubElement(node, f'{{{RI}}}attachment').set(f'{{{RI}}}filename', name)
            if latex in rendered:
                assets[name] = {'name': name, 'data': rendered[latex], 'latex': latex}
        else:
            node.tag = 'code'
            node.text = 'latex: ' + latex
    return fragment(root), list(assets.values())
