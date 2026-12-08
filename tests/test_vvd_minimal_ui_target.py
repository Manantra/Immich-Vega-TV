# SPDX-License-Identifier: GPL-3.0-only
import subprocess
import unittest
from unittest.mock import Mock
from vvd_minimal_ui_target import COMPONENT,read_identity,ensure_identity

HEADER="application type pid id state lifespan\n"
ROW=COMPONENT+" I 123 9 VISIBLE PERMANENT\n"

class TargetGuardTest(unittest.TestCase):
    def command(self,state=HEADER+ROW,pressure="1"):
        return Mock(side_effect=[pressure+"\n",state])
    def test_exact_identity_and_commands(self):
        command=self.command()
        self.assertEqual(read_identity(command),("123","9"))
        self.assertEqual(command.call_args_list[1].args[0],
            ["vega","exec","vda","-s","emulator-5554","shell","vlcm list --app-id "+COMPONENT])
    def test_pressure_guard_precedes_device_query(self):
        command=self.command(pressure="2")
        with self.assertRaises(RuntimeError):read_identity(command)
        self.assertEqual(command.call_count,1)
    def test_invalid_or_invisible_process_rejected(self):
        for state in ("",HEADER,HEADER+ROW+ROW,HEADER+ROW.replace("VISIBLE","NOT_VISIBLE"),
                      HEADER+ROW.replace(COMPONENT,"com.manantra.immichvegatv.main"),
                      HEADER+ROW.replace("123","0"),HEADER+ROW.replace(" 9 "," -1 "),
                      "unexpected header\n"+ROW,HEADER+ROW+"other I 99 6 VISIBLE\n"):
            with self.subTest(state=state),self.assertRaises(RuntimeError):read_identity(self.command(state))
    def test_process_or_instance_change_rejected(self):
        ensure_identity(("123","9"),self.command())
        for expected in (None,("124","9"),("123","10")):
            with self.assertRaises(RuntimeError):ensure_identity(expected,self.command())
    def test_command_error_propagates(self):
        command=Mock(side_effect=subprocess.TimeoutExpired("sysctl",5))
        with self.assertRaises(subprocess.TimeoutExpired):read_identity(command)

if __name__=="__main__":unittest.main()
