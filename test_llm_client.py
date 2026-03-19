import sys
import os
from unittest.mock import Mock, patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.llm import LLMClient

def test_llm_client():
    """Test LLM client with mocked vLLM responses."""
    print("Testing LLM Client...")
    
    # Test 1: Mock successful risk detection
    print("\n[Test 1] Testing risk detection with mocked vLLM response...")
    
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "choices": [{
            "text": """RISK_DETECTED
Category: Pressure Selling
Confidence: 0.89
Regulation: MiFID II Art. 24
Explanation: Agent is creating artificial urgency by mentioning limited time offer."""
        }]
    }
    
    with patch('requests.post', return_value=mock_response):
        client = LLMClient(base_url="http://localhost:8000/v1")
        result = client.analyze_context(
            "This special offer expires in 1 hour! You need to deposit now!",
            "Agent"
        )
        
        if result:
            print(f"✓ Risk detected: {result.category}")
            print(f"  Confidence: {result.confidence}")
            print(f"  Regulation: {result.regulation_reference}")
            print(f"  Explanation: {result.explanation}")
        else:
            print("✗ No risk detected (unexpected)")
            return False
    
    # Test 2: Mock no risk response
    print("\n[Test 2] Testing normal conversation...")
    
    mock_response.json.return_value = {
        "choices": [{
            "text": "NO_RISK"
        }]
    }
    
    with patch('requests.post', return_value=mock_response):
        result = client.analyze_context(
            "Thank you for your inquiry. Let me explain our services.",
            "Agent"
        )
        
        if result is None:
            print("✓ No risk detected (correct)")
        else:
            print(f"✗ Unexpected risk: {result.category}")
            return False
    
    # Test 3: Test fallback when vLLM is unavailable
    print("\n[Test 3] Testing fallback detection when vLLM unavailable...")
    
    with patch('requests.post', side_effect=Exception("Connection refused")):
        result = client.analyze_context(
            "This special offer expires today!",
            "Agent"
        )
        
        if result and result.source == "Rules":
            print(f"✓ Fallback detection worked: {result.category}")
        else:
            print("✗ Fallback detection failed")
            return False
    
    print("\n✅ All tests passed!")
    return True

if __name__ == "__main__":
    success = test_llm_client()
    sys.exit(0 if success else 1)
