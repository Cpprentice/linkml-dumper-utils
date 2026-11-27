from linkml_runtime import SchemaView
from linkml_runtime.linkml_model import ClassDefinition, TypeDefinition, EnumDefinition, Element

from linkml_dumper_utils.find import find_all
from linkml_dumper_utils.xml.identification import extension_tag_filter_factory


class TagAwareSchemaView:

    def __init__(self, view: SchemaView):
        self.view = view

    def get_classes_by_tag(self, qualified_tag_name: str, imports: bool = True, strict: bool = False) -> list[ClassDefinition]:
        class_defs = find_all(self.view.all_classes(imports=imports).values(), extension_tag_filter_factory(qualified_tag_name))
        if strict and not class_defs:
            msg = f'No such class: "{qualified_tag_name}"'
            raise ValueError(msg)
        return class_defs

    def get_types_by_tag(self, qualified_tag_name: str, imports: bool = True, strict: bool = False) -> list[TypeDefinition]:
        type_defs = find_all(self.view.all_types(imports=imports).values(), extension_tag_filter_factory(qualified_tag_name))
        if strict and not type_defs:
            msg = f'No such type: "{qualified_tag_name}"'
            raise ValueError(msg)
        return type_defs

    def get_enums_by_tag(self, qualified_tag_name: str, imports: bool = True, strict: bool = False) -> list[EnumDefinition]:
        enum_defs = find_all(self.view.all_enums(imports=imports).values(),
                             extension_tag_filter_factory(qualified_tag_name))
        if strict and not enum_defs:
            msg = f'No such type: "{qualified_tag_name}"'
            raise ValueError(msg)
        return enum_defs


def get_linkml_element_from_tag(xml_tag: str, view: SchemaView, use_substitutes=True) -> Element:
    tag_aware_view = TagAwareSchemaView(view)
    classes = tag_aware_view.get_classes_by_tag(xml_tag)
    types = tag_aware_view.get_types_by_tag(xml_tag)
    enums = tag_aware_view.get_enums_by_tag(xml_tag)
    elements = [*classes, *types, *enums]

    if not use_substitutes:
        elements = [
            x for x in elements if not x.name.endswith('Substitute')
        ]

    if len(elements) == 0:
        raise ValueError(f'Cannot find entry for tag "{xml_tag}"')
    if len(elements) > 1:
        raise ValueError(f'Tag "{xml_tag}" is ambiguous in this model')
    return elements[0]
