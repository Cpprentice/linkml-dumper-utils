import collections
import re
from pathlib import Path
from types import SimpleNamespace
from typing import TextIO, Any

from hbreader import FileInfo
from linkml_runtime import SchemaView
from linkml_runtime.linkml_model import ClassDefinition, Element, TypeDefinition, EnumDefinition
from linkml_runtime.loaders.loader_root import Loader
from linkml_runtime.utils.yamlutils import YAMLRoot
import lxml.etree
from lxml.etree import _Element
from pydantic import BaseModel

from linkml_dumper_utils.xml.identification import _prefixed_name, convert_xml_name_to_uri, _prefixed_name_from_tag, \
    _local_name_from_tag
from linkml_dumper_utils.xml.schemaview import get_linkml_element_from_tag


ParserOutputType = BaseModel | YAMLRoot | list[BaseModel] | list[YAMLRoot] | None
LinkmlType = ClassDefinition | TypeDefinition | EnumDefinition | None


class XmlLoader(Loader):

    def _load_from_string(self, data: str, base_path: Path, view: SchemaView) -> dict:

        prefix = data[:150]
        declaration_match = re.search(r'<\?xml.+encoding="([^"]+)"\?>', prefix, re.IGNORECASE)
        if declaration_match:
            data = data.encode(declaration_match.group(1))

        root: lxml.etree._Element = lxml.etree.fromstring(data, base_url=str(base_path))

        root_class = get_linkml_element_from_tag(root.tag, view, use_substitutes=False)
        if not isinstance(root_class, ClassDefinition):
            raise ValueError('Root is not a class')

        return self._parse_recursive(root, root_class, view, f'/{_prefixed_name(root)}')


    def _parse_recursive(self, xml_element: _Element, linkml_element: Element, view: SchemaView, xpath: str) -> dict:

        prefixed_name = _prefixed_name(xml_element)

        data: dict = {
            'xml_type_designator': convert_xml_name_to_uri(xml_element.tag)
        }

        active_element: LinkmlType = linkml_element

        if isinstance(active_element, ClassDefinition):

            if active_element.union_of is not None and len(active_element.union_of) > 0:
                # potential_results = []
                potential_result = None
                for potential_class_name in active_element.union_of:
                    potential_element = view.get_element(potential_class_name)
                    if potential_element is None:
                        # it seems we did not parse that into the schema
                        continue
                    tag_names = potential_element.extensions['xml:qualifiedNames'].value
                    if xml_element.tag in tag_names:
                        potential_result = self._parse_recursive(xml_element, potential_element, view, xpath)
                        break
                else:
                    raise ValueError('Could not find match between union tags and active xml element tag')
                    # try:
                    #     potential_result = self._parse_recursive(xml_element, potential_class, view, tag_lookup, xpath)
                    #     potential_results.append(potential_result)
                    # except Exception as e:
                    #     # TODO limit exceptions
                    #     _ = 42
                # if len(potential_results) == 0:
                #     raise ValueError('no suiting union member found to parse active xml element')
                # elif len(potential_results) > 1:
                #     raise ValueError('multiple union members match the active xml element')
                # return potential_results[0]
                return potential_result

            slots = view.class_induced_slots(active_element.name)
            # slot_tag_lookup = {
            #     slot.extensions['xml:fullName'].value: slot
            #     for slot in slots
            #     if 'xml:fullName' in slot.extensions
            # }

            # kinds = {
            #     slot.extensions['xml:kind'].value
            #     for slot in slots
            #     if 'xml:kind' in slot.extensions
            # }

            raw_slot_lookup = collections.defaultdict(list)
            for slot in slots:
                if 'xml:qualifiedNames' in slot.extensions:
                    for qname in slot.extensions['xml:qualifiedNames'].value:
                        raw_slot_lookup[qname].append(slot)
                        raw_slot_lookup[_prefixed_name_from_tag(qname, xml_element.nsmap)].append(slot)
                        raw_slot_lookup[_local_name_from_tag(qname, xml_element.nsmap)].append(slot)


            slot_lookup = dict(
                pair
                for slot in slots
                if 'xml:qualifiedNames' in slot.extensions
                for full_name in slot.extensions['xml:qualifiedNames'].value
                for pair in [
                    (full_name, slot),
                    (_prefixed_name_from_tag(full_name, xml_element.nsmap), slot),
                    (_local_name_from_tag(full_name, xml_element.nsmap), slot)
                ]
            )

            # slot_tag_lookup = dict(
            #     pair
            #     for slot in slots
            #     if 'xml:qualifiedNames' in slot.extensions
            #     and 'xml:kind' in slot.extensions
            #     and slot.extensions['xml:kind'].value == 'XsdElement'
            #     for full_name in slot.extensions['xml:qualifiedNames'].value
            #     for pair in [
            #         (full_name, slot),
            #         (_prefixed_name_from_tag(full_name, xml_element.nsmap), slot),
            #         (_local_name_from_tag(full_name, xml_element.nsmap), slot)
            #         # This last record using the local name could have duplicates between an element and an attribute
            #         #  which could result in fetching the wrong one. Lookup for tags should not be
            #         #  affected as these use full names. The proper solution would be to encode in the extensions
            #         #  whether the slot is an xml attribute, xml text, or xml tag
            #     ]
            # )
            #
            # slot_attribute_lookup = dict(
            #     pair
            #     for slot in slots
            #     if 'xml:qualifiedNames' in slot.extensions
            #     and 'xml:kind' in slot.extensions
            #     and slot.extensions['xml:kind'].value in {'XsdA11Attribute', 'Xsd10Attribute', 'XsdAttribute'}
            #     for full_name in slot.extensions['xml:qualifiedNames'].value
            #     for pair in [
            #         (full_name, slot),
            #         (_prefixed_name_from_tag(full_name, xml_element.nsmap), slot),
            #         (_local_name_from_tag(full_name, xml_element.nsmap), slot)
            #     ]
            # )

            # slot_special_lookup = dict(
            #     (full_name, slot)
            #     for slot in slots
            #     if 'xml:fullName' in slot.extensions
            #     for full_name in [slot.extensions['xml:fullName'].value]
            #     # TODO this likely should also become a list
            # )

            text = xml_element.text
            if text is not None:
                text = text.strip()
            if text:
                slot = slot_lookup.get('text()', None)
                if slot is None:
                    raise ValueError('Could not find text slot')
                slot_name = slot.name.replace(' ', '_')
                data[slot_name] = text
            for attribute_key, value in xml_element.attrib.items():
                # if ':' not in attribute_key:
                #     attribute_key = f'{xml_element.prefix}:{attribute_key}'  # Unfortunately, the xml element prefix is not always correct so this does not work
                slot = slot_lookup.get(attribute_key, None)
                if slot is None: raise ValueError('Could not find slot for attribute')
                # range_types = [r.range for r in slot.exactly_one_of + [slot] if r.range is not None]
                # coerced_values = []
                # for t in range_types:
                #     type_def = view.get_type(t)
                #     # importlib.
                #     coerced_values.append()
                slot_name = slot.name.replace(' ', '_')
                if slot.multivalued:
                    if slot_name not in data:
                        data[slot_name] = []
                    data[slot_name].append(value)  # TODO split string?
                else:
                    data[slot_name] = value

            for child in xml_element:
                slot = slot_lookup.get(child.tag, None)
                if slot is None: raise ValueError('Could not find slot for child')

                def produce(child_linkml_element: Element) -> Any:
                    return self._parse_recursive(
                        child,
                        child_linkml_element,
                        view,
                        f'{xpath}/{_prefixed_name(child)}'
                    )

                if slot.exactly_one_of is not None and len(slot.exactly_one_of) > 0:
                    matches = []
                    for slot_expression in slot.exactly_one_of:
                        try:
                            child_linkml_element = view.get_element(slot_expression.range)
                            child_qnames_ext = child_linkml_element.extensions.get('xml:qualifiedNames', SimpleNamespace(value=[]))
                            child_qnames = child_qnames_ext.value
                            if child.tag not in child_qnames:
                                continue
                            matches.append(produce(child_linkml_element))
                        except:
                            continue
                    if len(matches) != 1:
                        raise ValueError('Could not properly parse exactly_one_of')
                    val = matches[0]
                else:
                    val = produce(view.get_element(slot.range))

                slot_name = slot.name.replace(' ', '_')
                if slot.multivalued:
                    if slot_name not in data:
                        data[slot_name] = []
                    data[slot_name].append(
                        val
                    )
                else:
                    data[slot_name] = val
        elif isinstance(active_element, TypeDefinition):
            text = xml_element.text
            if text is not None:
                text = text.strip()
            return text
        elif isinstance(active_element, EnumDefinition):
            raise NotImplementedError('enum')

        return data

    def load_any(
            self,
            source: str | dict | TextIO | Path,
            target_class: type[BaseModel | YAMLRoot],
            *,
            base_dir: str | None = None,
            metadata: FileInfo | None = None,
            view: SchemaView | None = None,
            **_
    ) -> ParserOutputType:

        if view is None:
            raise ValueError('Must provide view kwarg with the SchemaView')

        def loader(data: str | dict, info: FileInfo) -> dict | list | None:
            parsed = self._load_from_string(data, None, view)
            return parsed

        if metadata is None:
            metadata = FileInfo()
        if base_dir is not None:
            metadata.base_path = base_dir

        # raw_data = self._read_source(source, metadata=metadata, base_dir=metadata.base_path)
        # parsed = self._load_from_string(raw_data, None, view)
        return self.load_source(source, loader, target_class, metadata=metadata)

