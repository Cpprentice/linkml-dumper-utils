import logging
from types import SimpleNamespace

from linkml_runtime import SchemaView
from linkml_runtime.dumpers.dumper_root import Dumper
from linkml_runtime.linkml_model import SlotDefinition, PermissibleValue
from linkml_runtime.utils.yamlutils import YAMLRoot
import lxml.etree
from lxml.etree import _Element
from pydantic import BaseModel


logger = logging.getLogger(__file__)


class XmlDumper(Dumper):

    def dump(self, element: BaseModel | YAMLRoot, to_file: str, view: SchemaView, **_) -> None:
        super().dump(element, to_file, view=view, **_)

    def dumps(self, element: BaseModel | YAMLRoot, view: SchemaView, **_) -> str:
        root = self.recurse(element, view, None)

        return lxml.etree.tostring(root, encoding='utf-8', xml_declaration=True, pretty_print=True).decode('utf-8')

    def recurse(
            self,
            element: BaseModel | YAMLRoot,
            view: SchemaView,
            parent: _Element | None = None,
            active_slot: SlotDefinition | None = None
    ):
        # type_lookup = view.element_by_schema_map()
        element_type = type(element)
        elm_name = element_type.__name__

        # this is false for everything that gets name sanitized during code generation
        # is_in_element_map = elm_name in type_lookup

        slot_name_map = view.slot_name_mappings()


        cn = tn = en = None
        if hasattr(element_type, 'class_name'):
            cn = element_type.class_name
        elif hasattr(element_type, 'type_name'):
            tn = element_type.type_name
        elif hasattr(element_type, 'enum_name'):
            en = element_type.enum_name
        else:

            # if not is_in_element_map:
            if active_slot is not None:
                kind_ext = active_slot.extensions._get('xml:kind', SimpleNamespace(value=None))
                qname_ext = active_slot.extensions._get('xml:qualifiedNames', SimpleNamespace(value=[]))
                if kind_ext.value in {'XsdAttribute', 'Xsd11Attribute', 'Xsd10Attribute'}:
                    parent.attrib[qname_ext.value[0]] = str(element)
                    return
                if 'text()' in qname_ext.value:
                    parent.text = str(element)  # we assume we ran into a primitive python type here
                    return
                range_type = view.get_type(active_slot.range)
                if range_type is not None:  # TODO this feels like a hacky solution - there should be a more clear way to determine if this is a single string element
                    child = lxml.etree.SubElement(parent, qname_ext.value[0])  # TODO this fails if the string element uses substitution groups
                    child.text = str(element)
                    return child
            raise ValueError(f"Element Type {elm_name} not found in schema")


        if en is not None:
            # Handle three cases for enum target types:
            if isinstance(element, str):  # case 1: string, look up PermissibleValue
                e = view.get_enum(en)
                element = e.permissible_values[element]
            elif not isinstance(element, PermissibleValue):  # case 3: EnumDefinitionImpl .code
                element = element.code
            # 3) do nothing, element is already PermissibleValue (PermissibleValueImpl.code)

            element: PermissibleValue

            # TODO inject in XML as correct type
            return

        if tn is not None:
            t = view.get_type(tn)

            # TODO inject in XML as correct type
            return


        class_def = view.get_class(cn)

        if parent is None:

            # handle namespaces for the root
            nsmap = {}
            for prefix, namespace in view.namespaces().items():
                uri = str(namespace)
                nsmap[prefix] = uri[:-1] if uri.endswith('#') else uri

            nsmap[None] = nsmap[view.schema.default_prefix]
            # del nsmap['@base']  # this causes trouble in the lxml implementation and we should technically not need it

            xml_element = lxml.etree.Element(class_def.extensions['xml:qualifiedNames'].value[0], nsmap=nsmap)
        else:
            xml_element = lxml.etree.SubElement(parent, class_def.extensions['xml:qualifiedNames'].value[0])

        element_vars = {k: v for k, v in vars(element).items() if not k.startswith("_")}
        type_added = False
        for k, v_or_list in element_vars.items():
            if k == 'xml_type_designator': continue

            if isinstance(v_or_list, list):
                vs = v_or_list
            elif isinstance(v_or_list, dict):
                vs = v_or_list.values()
            else:
                vs = [v_or_list]
            for v in vs:
                if v is None:
                    continue
                if k in slot_name_map:
                    k = slot_name_map[k].name
                else:
                    logger.error(f"Slot {k} not in name map")
                slot = view.induced_slot(k, cn)
                self.recurse(v, view, xml_element, slot)
        return xml_element
