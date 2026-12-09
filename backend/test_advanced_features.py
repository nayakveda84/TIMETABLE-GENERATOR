"""Smoke tests for persistent timetable administration features."""
import os, tempfile
import advanced_features as adv

def test_availability_and_validation():
    fd,path=tempfile.mkstemp(suffix=".db"); os.close(fd)
    old=adv.DB_PATH; adv.DB_PATH=path
    try:
        adv.set_availability("T1","Monday",1,True)
        assert len(adv.get_availability("T1"))==1
        payload={"schedule":[{"entry_id":"e1","day":"Monday","slot_id":1,"division_id":"D1","batch_name":"Full Class","primary_teacher_id":"T1","room_id":"R1","type":"theory"}]}
        result=adv.validate_schedule(payload)
        assert not result["valid"]
        adv.set_availability("T1","Monday",1,False)
        assert adv.validate_schedule(payload)["valid"]
    finally:
        adv.DB_PATH=old
        os.remove(path)

if __name__=="__main__":
    test_availability_and_validation()
    print("Advanced feature smoke tests passed.")
