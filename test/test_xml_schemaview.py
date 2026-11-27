import pytest
from linkml_runtime import SchemaView
from linkml_runtime.linkml_model import SchemaDefinition
from linkml_runtime.utils.schema_builder import SchemaBuilder
from pytest import fixture

from linkml_dumper_utils.xml.schemaview import TagAwareSchemaView
from linkml_dumper_utils.xml.identification import xml_qname_extension_tag


@fixture
def example_schema() -> SchemaDefinition:
    builder = SchemaBuilder('test')
    builder.add_defaults()

    builder.add_class(
        'TestClass',
        extensions=[
            {'tag': xml_qname_extension_tag, 'value': ['ex:test']}
        ]
    )

    return builder.schema


@fixture
def tag_aware_view(example_schema: SchemaDefinition) -> TagAwareSchemaView:
    return TagAwareSchemaView(SchemaView(example_schema))


def test_get_classes_by_tag(tag_aware_view: TagAwareSchemaView):
    classes = tag_aware_view.get_classes_by_tag('ex:test')
    assert len(classes) == 1

    classes = tag_aware_view.get_classes_by_tag('ex:invalid')
    assert len(classes) == 0

    with pytest.raises(ValueError):
        classes = tag_aware_view.get_classes_by_tag('ex:invalid', strict=True)
