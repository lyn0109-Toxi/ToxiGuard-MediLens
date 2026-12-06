import json
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import pytest
from mfds_live import active_strengths, search, MFDSUnavailable

G = {"ITEM_SEQ":"197900277","ITEM_NAME":"게보린정(수출명:돌로린정)",
     "ENTP_NAME":"삼진제약(주)","CANCEL_NAME":"정상","CANCEL_DATE":None,
     "MAIN_ITEM_INGR":"[M040353]아세트아미노펜|[M040499]이소프로필안티피린|[M223183]카페인무수물",
     "MATERIAL_NAME":";".join(f"총량 : 1정589.3밀리그램|성분명 : {name}|분량 : {amount}|단위 : 밀리그램|규격 : KP|성분정보 :" for name,amount in
                              (("아세트아미노펜",300),("카페인무수물",50),("이소프로필안티피린",150)))}

def test_active_values_from_observed_label():
    rows = active_strengths(G,"ko")
    assert {a["name"]:a["quantity"]["numerator"]["value"] for a in rows} == {
        "아세트아미노펜":"300","카페인무수물":"50","이소프로필안티피린":"150"}
    assert {tuple(a["quantity"]["denominator"].values()) for a in rows} == {("1","정")}

@pytest.mark.parametrize("edit",[G["MATERIAL_NAME"].replace("1정589.3","1정588.0",1),
    G["MATERIAL_NAME"].replace("300|단위", "300~310|단위"),
    G["MATERIAL_NAME"].replace("성분정보 :;","성분정보 : 염기 250 mg;",1),
    G["MATERIAL_NAME"]+";"+G["MATERIAL_NAME"].split(";")[0]])
def test_ambiguous_basis_or_material_not_promoted(edit):
    result = active_strengths(dict(G,MATERIAL_NAME=edit),"ko")
    assert len(result) == 3
    assert not any(a["quantity"]["numerator"]["value"] for a in result)

def get(query, rows, count=None):
    with patch("mfds_live.build_opener") as mock:
        body={"items":rows,"totalCount":len(rows) if count is None else count}
        mock.return_value.open.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"header":{"resultCode":"00"},"body":body}).encode()
        result=search(query,"test%2Bkey")
        args=parse_qs(urlsplit(mock.return_value.open.call_args.args[0]).query)
    return result,args

def test_exact_item_name_and_code_with_no_foreign_or_withdrawn_substitution():
    bad = [dict(G,ITEM_SEQ="200001279"),dict(G,CANCEL_DATE="20261206"),dict(G,CANCEL_NAME="취하")]
    (result,truncated),args = get("197900277",[G,*bad])
    assert [r["ITEM_SEQ"] for r in result] == ["197900277"]
    assert args["item_seq"] == ["197900277"] and args["serviceKey"] == ["test+key"]
    assert not truncated
    (result,truncated),args = get("게보린정",[G,dict(G,ITEM_NAME="다른제품")],25)
    assert len(result) == 1 and args["item_name"] == ["게보린정"] and truncated

def test_credential_not_traced():
    with patch("mfds_live.build_opener") as mock:
        mock.return_value.open.side_effect=ValueError("request contained a server secret")
        with pytest.raises(MFDSUnavailable) as err:
            search("게보린정","testkey")
    assert str(err.value) == "MFDS lookup unavailable"
    assert err.value.__suppress_context__
