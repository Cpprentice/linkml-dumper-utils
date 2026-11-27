import re
from typing import Callable

import rdflib
from linkml_runtime.linkml_model import Element
from lxml.etree import _Element

_conversion_regex = re.compile(r'^(?:\{([^}]+)})?(.+)$')
def convert_xml_name_to_uri(xml_name: str) -> rdflib.URIRef:
    match = re.match(_conversion_regex, xml_name)
    namespace, fragment = match.groups()
    namespace_delimiter = '#'
    if namespace is not None:
        return rdflib.URIRef(namespace + namespace_delimiter + fragment)
    return rdflib.URIRef(f'http://example.com#{fragment}')


def get_xml_tag_name_from_uri(ref: rdflib.URIRef) -> str:
    cleaned = ref.removeprefix('http://example.com#')
    g = rdflib.Graph()
    g.compute_qname()


xml_qname_extension_tag = 'xml:qualifiedNames'
def extension_tag_filter_factory(qualified_tag_name: str) -> Callable[[Element], bool]:
    def filter_func(element: Element) -> bool:
        if xml_qname_extension_tag in element.extensions:
            return qualified_tag_name in element.extensions[xml_qname_extension_tag].value
        return False
    return filter_func


def _prefixed_name(e: _Element) -> str:
    prefix = f'{e.prefix}:' if e.prefix is not None else ''
    return prefix + e.tag.replace('{' + e.nsmap[e.prefix] + '}', '')


def _prefixed_name_from_tag(tag: str, nsmap: dict[str, str]) -> str:
    for prefix, uri in nsmap.items():
        tag = tag.replace('{' + uri + '}', f'{prefix}:')
    return tag


def _local_name_from_tag(tag: str, nsmap: dict[str, str]) -> str:
    prefixed = _prefixed_name_from_tag(tag, nsmap)
    return prefixed.rsplit(':', 1)[-1]
