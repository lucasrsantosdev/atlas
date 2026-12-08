"""Ported compatible behavioral checks from main/test_mosaic_pipeline.py."""
import pytest
from atlas.mosaic.models import MosaicRequest, IntentType, CapabilityType
from atlas.mosaic.service import MosaicService
@pytest.mark.parametrize('text,intent', [('Olá Atlas',IntentType.CONVERSATION),('O que é inteligência artificial?',IntentType.QUESTION),('Lembre que estudo Python',IntentType.MEMORY_REQUEST),('Não memorize minha senha',IntentType.MEMORY_REQUEST),('Procure o documento de arquitetura',IntentType.RETRIEVAL),('Execute o programa',IntentType.COMMAND)])
def test_intents(text,intent):
    assert MosaicService().analyze(MosaicRequest(text)).intent==intent

def test_no_implicit_memory():
    assert MosaicService().analyze(MosaicRequest('Lembre que estudo Python')).memory_candidates==()

def test_code_contract():
    r=MosaicService().analyze(MosaicRequest('Crie um código Python'))
    assert r.is_task and CapabilityType.CODE in r.required_capabilities
