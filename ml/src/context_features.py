"""Unlearned contextual observations used as model features, never standalone verdicts."""
import re
from sklearn.base import BaseEstimator,TransformerMixin
from .data_audit import normalized_text


PATTERNS={
 'promotion':r'\badvertisement\b|\bpromotional\b|\bmarketing\b|\bad:|\bpromotion\b|विज्ञापन|प्रचार|જાહેરાત|પ્રચાર',
 'no_payment_requested':r'\bno (?:advance )?payment(?: is)? (?:requested|needed|required)|\bno (?:advance )?payment\b|does not charge|do not (?:pay|send money)|not (?:need|required).{0,20}(?:pay|payment)|(?:payment|advance).{0,20}(?:nahi|nahin|mat)|(?:भुगतान|शुल्क|पैसा).{0,35}(?:नहीं|न दें)|(?:ચુકવણી|ફી|પૈસા).{0,35}(?:નથી|નહીં|ન આપો)',
 'protective_secret_context':r'(?:do not|never|don.t).{0,30}(?:share|disclose|give|send).{0,30}(?:otp|password|pin|secret)|(?:do not|never).{0,20}share.{0,25}(?:anyone|caller)|(?:otp|password|pin).{0,35}(?:mat bat|mat bhej|nahi maang|nahin maang)|(?:ओटीपी|पिन|पासवर्ड).{0,45}(?:न बत|न दें|न भेज|नहीं मांग)|(?:ઓટીપી|પિન|પાસવર્ડ).{0,45}(?:ન આપ|ન જણાવ|ન મોકલ|નહીં માંગ|માંગતી નથી)',
 'no_secret_needed':r'no.{0,18}(?:pin|otp).{0,25}(?:needed|required)|(?:pin|otp).{0,35}(?:not need|not required|zaroori nahi)|(?:पिन|ओटीपी).{0,35}(?:जरूरी नहीं|आवश्यक नहीं)|(?:પિન|ઓટીપી).{0,35}(?:જરૂર નથી|જરૂરી નથી)',
 'private_payment_request':r'(?:personal|private).{0,25}(?:wallet|account|payment)|(?:निजी|अपने).{0,20}(?:वॉलेट|खाते).{0,25}(?:भेज|शुल्क|पैस)|(?:ખાનગી|મારા).{0,25}(?:વૉલેટ|ખાતા).{0,30}(?:મોકલ|ફી|ચાર્જ)',
 'routine_status':r'\bscheduled\b|\breceipt\b|\bstatement\b|\bappointment\b|\bconfirmed\b|\bprocessed\b|\binterview\b|रसीद|विवरण|साक्षात्कार|रसमीद|રસીદ|સ્ટેટમેન્ટ|ઇન્ટરવ્યૂ|પહોંચશે',
 'secrecy_pressure':r'do not (?:contact|tell|disconnect)|keep.{0,20}(?:secret|private)|family.{0,20}secret|परिवार.{0,25}(?:छिपा|गुप्त)|बैंक को.{0,25}न दें|પરિવારથી.{0,25}છુપા|બેંકને.{0,25}ન કહો',
 'urgent_threat':r'\bimmediately\b|\bdisable\b|\bblocked\b|\bfrozen\b|\barrest\b|\bdisconnected\b|तुरंत|अभी|बंद कर|गिरफ्तार|अरेस्ट|તરત|હમણાં|બંધ કરી|ધરપકડ',
 'secret_term':r'\botp\b|\bpin\b|\bcvv\b|\bpassword\b|one.time.password|ओटीपी|पासवर्ड|सीवीवी|ઓટીપી|પાસવર્ડ|સીવીવી',
 'external_link':r'https?://|www\.'}
COMPILED={key:re.compile(value,re.I) for key,value in PATTERNS.items()}


class ContextSignals(BaseEstimator,TransformerMixin):
    def fit(self,X,y=None): return self
    def transform(self,X):
        result=[]
        for raw in X:
            text=normalized_text(raw)
            row={name:float(bool(pattern.search(text))) for name,pattern in COMPILED.items()}
            # Both protective and coercive signals may coexist in deceptive messages.
            row['mixed_protection_and_pressure']=row['protective_secret_context']*max(row['urgent_threat'],row['private_payment_request'],row['secrecy_pressure'])
            result.append(row)
        return result
