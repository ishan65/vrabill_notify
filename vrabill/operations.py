"""This contains classes to implement the feature"""
import os
import csv
import json
import requests
import datetime
from requests.packages.urllib3.exceptions import InsecureRequestWarning
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import logging


LOG = logging.getLogger(__name__)


class CSVOperation:
    """
    This class will perform the operation with respect to the CSV.
    """

    def __init__(self) -> None:
        self.dictdata = None
        self.numoflineloaded = None
        self.filename = None

    def load_deployment_csv(self, filename: str) -> dict:
        """loads the value from the file to the memory.

        Args:
            filename (str): The complete path of file location and filename
            eg: ./source/filename.csv

        Returns:
            dict: deployment name is key and it's parameter as values
        """
        self.dictdata = {}
        self.filename = os.path.basename(filename)
        with open(filename) as csv_file:
            csv_reader = csv.reader(csv_file, delimiter=",")
            line_count = 0
            for row in csv_reader:
                if line_count >= 1 and len(row) > 0:
                    self.dictdata[row[0]] = {}
                    self.dictdata[row[0]]["delete_time"] = row[1]
                    self.dictdata[row[0]]["cpu_price"] = row[2]
                    self.dictdata[row[0]]["memory_price"] = row[3]
                    self.dictdata[row[0]]["storage_price"] = row[4]
                    # self.dictdata[row[0]]["total_price"] = row[5]
                line_count += 1
        self.numoflineloaded = line_count - 1
        LOG.info(
            f"{self.numoflineloaded} of deployment object mentioned in the  {self.filename}"
        )
        return self.dictdata

    def load_vm_info_csv(self, filename: str) -> dict:
        """loads the value from the file to the memory.

        Args:
            filename (str): The complete path of file location and filename
            eg: ./source/filename.csv

        Returns:
            dict: VM name is key and it's parameter as values
        """
        self.dictdata = {}
        self.filename = os.path.basename(filename)
        with open(filename) as csv_file:
            csv_reader = csv.reader(csv_file, delimiter=",")
            line_count = 0
            for row in csv_reader:
                if line_count >= 1 and len(row) > 0:
                    name = row[0]
                    inc = 1
                    while name in self.dictdata.keys():
                        name = f"{name}___{inc}"
                        inc = inc + 1
                    self.dictdata[name] = {}
                    self.dictdata[name]["create_time"] = row[1]
                    self.dictdata[name]["delete_time"] = row[2]
                    self.dictdata[name]["hostname"] = row[3]
                    self.dictdata[name]["os"] = row[4]
                    self.dictdata[name]["tags"] = (
                        row[5].replace("[", "").replace("]", "").split(",")
                    )
                    self.dictdata[name]["vcenter"] = row[6]
                line_count += 1
        self.numoflineloaded = line_count - 1
        LOG.info(
            f"{self.numoflineloaded} of VM object mentioned in the  {self.filename}"
        )
        return self.dictdata

    def record_number(self) -> int:
        """Number of records read from CSV.

        Returns:
            int: the number of records read from the CSV
        """
        return self.numoflineloaded

    @property
    def current_loaded_data(self) -> dict:
        return self.dictdata

    def savejsonfile(self, output_file: str):
        """To save the read object in the json file.

        Args:
            output_file (str): Name of the file in which this json information need to be saved
        """
        with open(output_file, "w") as jsonfile:
            json.dump(self.current_loaded_data, jsonfile)

    def write_to_csv(self, new_file: str, data: list):
        """This will save the object to the csv.

        Args:
            new_file (str): The location of the file to which the processed data need to be saved
            data (list): this is multidimentional array eg: data = [[row1][row2][row3]] and row1 = [d0,d1,d2,d3,d4,d5,d6,d7]
        """
        with open(new_file, "w", newline="") as csv_file:
            csv_writer = csv.writer(
                csv_file, delimiter=",", quotechar='"', quoting=csv.QUOTE_MINIMAL
            )
            for row in data:
                csv_writer.writerow(row)

    @property
    def current_loaded_file(self) -> str:
        return self.filename


class InvalidToken(Exception):
    """To return exception on the invalid token.

    Args:
        Exception : Inherited default Exception class
    """

    def __init__(self, message, payload):
        super(InvalidToken, self).__init__(message, payload)
        self.message = message
        self.payload = payload


class HTTPSOperation:
    """This class will be utilized to perform the HTTP requests."""

    def __init__(
        self,
        username: any,
        password: any,
        cloudurl: any,
        path: any = "",
        ssl_verify: bool = False,
    ) -> None:
        self.username = username
        self.cloudurl = cloudurl
        self.password = password
        self.headers = {
            "Content-type": "Application/json",
            "Accept": "Application/json",
        }
        self.ssl_verify = ssl_verify
        self.path = path
        self.login()

    def _format_url(self, path):
        """Formats the REST URL to use for API calls."""
        return "%s%s" % (self.cloudurl, path)

    def login(self):
        """Generate Token for the API call.

        Raises:
            InvalidToken: The exception for unable to generate token
            requests.exceptions.HTTPError: Handle exeption with the failed communication with API

        Returns:
            str: return the bearer token
        """
        r = None
        try:
            if not self.ssl_verify:
                try:
                    requests.packages.urllib3.disable_warnings(InsecureRequestWarning)
                except AttributeError:
                    pass
            payload = {"username": self.username, "password": self.password}
            self.path = "/csp/gateway/am/api/login"
            r = requests.post(
                url=self._format_url(self.path),
                headers=self.headers,
                verify=self.ssl_verify,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            )
            token = json.loads(r.content)
            if "cspAuthToken" in token.keys():
                self.headers["Authorization"] = "Bearer " + token["cspAuthToken"]
                return self.headers
            else:
                raise InvalidToken(
                    "No bearer token found in response. Response was:",
                    json.dumps(token),
                )
        except requests.exceptions.ConnectionError as e:
            LOG.critical(f"Unable to connect to server {self.cloudurl}")
            LOG.critical(f"Exception was {e} ")
            exit()
        except requests.exceptions.HTTPError:
            raise requests.exceptions.HTTPError(
                "HTTP error. Status code was:", r.status_code
            )

    def get(self, url: str, payload: dict = None) -> requests:
        """GET API CALL.

        Args:
            url (str): specify the base path for API Call
            payload (dict): specify the param for API Call

        Returns:
            requests object: GET object of requests object
        """
        return requests.get(
            self._format_url(url),
            headers=self.headers,
            params=payload,
            verify=self.ssl_verify,
        )

    def post(self, url: str, payload: dict) -> requests:
        """POST API CALL.

        Args:
            url (str): specify the base path for API Call
            payload (dict): data to be post for API Call

        Returns:
            requests object: POST object of requests object
        """
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return requests.post(
            self._format_url(url),
            headers=self.headers,
            data=data,
            verify=self.ssl_verify,
        )


class VRAOperation:
    def __init__(
        self, username: any, password: any, url: any, ssl_verify: bool = False
    ) -> None:
        self.url = url
        self.username = username
        self.password = password
        self.ssl_verigy = ssl_verify
        self.deployment_meta = None
        self.vm_info = None
        self.deploy_vm_map = None

    def fetchdeployments(self):
        """To GET request for the deployments object.

        Returns:
            dict: returned data from deployement API call
        """
        httpclient = HTTPSOperation(
            username=self.username, password=self.password, cloudurl=self.url
        )
        data = {
            "size": 999999,
        }
        return httpclient.get("/deployment/api/deployments", data)

    def filter_deployment_info(self):
        """filter the required information from the deployments object.

        Returns:
            dict: return the required information of deployment
        """
        self.deployment_meta = {}
        deployments = self.fetchdeployments()
        content = json.loads(deployments.content)
        for data in content["content"]:
            if "name" in data.keys():
                self.deployment_meta[data["name"]] = {}
                self.deployment_meta[data["name"]]["id"] = data["id"]
                self.deployment_meta[data["name"]]["ownedBy"] = data["ownedBy"]
                self.deployment_meta[data["name"]]["createdBy"] = data["createdBy"]
                self.deployment_meta[data["name"]]["createdAt"] = data["createdAt"]
        return self.deployment_meta

    def fetch_virtualmachines(self):
        """To GET request for the VM object.

        Returns:
            dict: returned data from VM API call
        """
        httpclient = HTTPSOperation(
            username=self.username, password=self.password, cloudurl=self.url
        )
        return httpclient.get("/iaas/api/machines")

    def filter_virtualmachines_info(self):
        """filter the required information from the VM object.

        Returns:
            dict: return the required information of VM
        """
        self.vm_info = {}
        vms = self.fetch_virtualmachines()
        content = json.loads(vms.content)
        for data in content["content"]:
            if "name" in data.keys():
                self.vm_info[data["name"]] = {}
                self.vm_info[data["name"]]["id"] = data["id"]
                self.vm_info[data["name"]]["hostname"] = (
                    "- " if "hostname" not in data.keys() else data["hostname"]
                )
                self.vm_info[data["name"]]["tags"] = (
                    "- " if "tags" not in data.keys() else data["tags"]
                )
                self.vm_info[data["name"]]["deploymentId"] = (
                    "- " if "deploymentId" not in data.keys() else data["deploymentId"]
                )
        return self.vm_info

    def filter_deploymentid_with_vm_info(self):
        """Map the deployment ID with the deployment name.

        Returns:
            dict: map the deployment id with the VM in the deployment
        """
        self.deploy_vm_map = {}
        vms = self.filter_virtualmachines_info()
        for info in vms.items():
            tmp = {}
            tmp["VM"] = info[0]
            tmp["id"] = info[1]["id"]
            tmp["hostname"] = info[1]["hostname"]
            tmp["tags"] = info[1]["tags"]
            if info[1]["deploymentId"] not in self.deploy_vm_map.keys():
                self.deploy_vm_map[info[1]["deploymentId"]] = []
            self.deploy_vm_map[info[1]["deploymentId"]].append(tmp)
        return self.deploy_vm_map


class Email:
    def __init__(self, port: int, server: str, useremail: any, passwd: any) -> None:
        """Email init.

        Args:
            port (int): port number for SMTP protocol communication
            server (str): SMTP server name
            useremail (any): If authenticated SMTP then username for AUTH
            passwd (any): If authenticated SMTP then password for AUTH
        """
        self.port = port
        self.server = server
        self.passwd = passwd
        self.user = useremail

    def sending_email(
        self,
        sender: str,
        receiver: list,
        message: str,
        subject: str = "",
        attachment=None,
    ) -> tuple:
        """To send Emails.

        Args:
            sender (str): Mail sender
            receiver (list): Mail receiver
            message (str): Message to be delivered
            subject (str, optional): Subject to be mentioned. Defaults to "".
            attachment (str, optional): attachment need to be delivered to the receiver. Defaults to None.

        Returns:
            tuple: return success list and fail list of the recipent
        """
        success = []
        fail = []
        for to in receiver:
            body = message
            msg = MIMEMultipart()
            msg["From"] = sender
            msg["To"] = to
            msg["Subject"] = subject

            msg.attach(MIMEText(body, "plain"))

            if attachment:
                file_to_send = open(attachment, "rb")

                attachment_package = MIMEBase("application", "octet-stream")
                attachment_package.set_payload((file_to_send).read())
                encoders.encode_base64(attachment_package)
                attachment_package.add_header(
                    "Content-Disposition",
                    "attachment; filename= " + os.path.basename(attachment),
                )
                msg.attach(attachment_package)

            information = msg.as_string()
            LOG.info("Connecting to server...")
            mail_server = smtplib.SMTP(self.server, self.port)
            try:
                mail_server.sendmail(sender, to, information)
                success.append(to)
            except smtplib.SMTPSenderRefused:
                mail_server.starttls()
                mail_server.login(self.user, self.passwd)
                LOG.info("Succesfully connected to server")
                LOG.info(f"Sending email to: {to}...")
                try:
                    mail_server.sendmail(sender, to, information)
                    success.append(to)
                except smtplib.SMTPRecipientsRefused:
                    fail.append(to)
            except smtplib.SMTPRecipientsRefused:
                fail.append(to)
            LOG.info(f"Email sent to: {to}")
        mail_server.quit()
        return (success, fail)
