"""Expose editable document structure while keeping provider-owned XML on the server."""
import re
import secrets
from copy import deepcopy
from html.entities import name2codepoint

from fastapi import HTTPException
from lxml import etree

from ..authoring.storage import AC, RI, TAGS, EDITABLE_BLOCKS, INLINE_TAGS, fragment

MACRO = f'{{{AC}}}structured-macro'
RICH = f'{{{AC}}}rich-text-body'
WRAPPERS = {RICH: 'studio-body', MACRO: 'studio-box',
            **{f'{{{AC}}}{tag}': 'studio-' + tag for tag in ('layout', 'layout-section', 'layout-cell', 'link', 'link-body')},
            **{tag: 'studio-' + tag for tag in ('div', 'span', 'a', 'thead', 'tfoot', 'caption') if tag not in TAGS}}
BOXES = {'panel', 'info', 'tip', 'warning', 'note', 'expand'}
ENTITIES = re.compile(r'<!\[CDATA\[.*?\]\]>|<!--.*?-->|&([A-Za-z][A-Za-z0-9]+);', re.S)


def parse(value):
    def normalize(match):
        name = match[1]
        if name in name2codepoint and name not in {'amp', 'lt', 'gt', 'quot', 'apos'}:
            return f'&#{name2codepoint[name]};'
        return match[0]

    try:
        wrapper = f'<root xmlns:ac="{AC}" xmlns:ri="{RI}" xmlns:at="http://atlassian.com/template">'
        return etree.fromstring((wrapper + ENTITIES.sub(normalize, value) + '</root>').encode(),
                                etree.XMLParser(resolve_entities=False, no_network=True, strip_cdata=False))
    except etree.XMLSyntaxError:
        raise HTTPException(422, '이 페이지의 Storage Format을 읽을 수 없습니다.') from None


class Document:
    def __init__(self, storage):
        self.originals = {}
        self.root = parse(storage)
        for child in list(self.root):
            self.protect(child)

    def protect(self, node):
        tag = node.tag
        editable = tag in TAGS or (tag in WRAPPERS and (tag != MACRO or node.get(f'{{{AC}}}name') in BOXES))
        if not editable or node.attrib or tag in WRAPPERS:
            key = str(len(self.originals))
            self.originals[key] = deepcopy(node) if not editable else (tag, dict(node.attrib))
            if not editable:
                locked = etree.Element('studio-object', ref=key)
                locked.tail = node.tail
                node.getparent().replace(node, locked)
                return
            node.attrib.clear()
            node.set('ref', key)
            if tag in WRAPPERS:
                node.tag = WRAPPERS[tag]
        for child in list(node):
            self.protect(child)

    def restore(self, value, *, mark=False):
        root = parse(value)
        seen = set()
        markers = {}
        prefix = 'studio-edit-' + secrets.token_hex(12) + '-'
        for index, node in enumerate(list(root.iterdescendants())):
            ref = node.get('ref')
            if ref is None:
                if node.tag not in TAGS or node.attrib:
                    raise HTTPException(422, '편집 결과에 지원하지 않는 요소가 있습니다.')
            else:
                original = self.originals.get(ref)
                if original is None or ref in seen or set(node.attrib) != {'ref'}:
                    raise HTTPException(422, '원본 개체 참조를 확인할 수 없습니다.')
                seen.add(ref)
                if isinstance(original, etree._Element):
                    if node.tag != 'studio-object' or len(node) or node.text:
                        raise HTTPException(422, '원본 개체가 변경되었습니다.')
                    restored = deepcopy(original)
                    restored.tail = node.tail
                    node.getparent().replace(node, restored)
                    continue
                tag, attrs = original
                if node.tag != WRAPPERS.get(tag, tag):
                    raise HTTPException(422, '원본 요소의 종류가 변경되었습니다.')
                node.tag = tag
                node.attrib.clear()
                node.attrib.update(attrs)
            if mark and node.tag in EDITABLE_BLOCKS and all(
                    child.tag in INLINE_TAGS and not child.attrib for child in node.iterdescendants()):
                marker = prefix + str(index)
                markers[marker] = (index, node.tag)
                etree.SubElement(node, 'strong').text = marker
        if self.originals.keys() != seen:
            raise HTTPException(422, '첨부 또는 서식이 누락되어 변경을 적용하지 않았습니다.')
        return fragment(root), markers
