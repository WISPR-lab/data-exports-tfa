import os
import re
from io import StringIO
import pandas as pd
import polars as pl
import json
import hjson
import json5
import demjson3
from bs4 import BeautifulSoup
import html5lib
from typing import Union
from collections import defaultdict
import logging
from pprint import pprint


# =================================================================================================
# =================================================================================================
# =================================================================================================
# ===================                                                           ===================
# ===================                   READ RAW FILE CONTENT                   ===================
# ===================                                                           ===================
# =================================================================================================
# =================================================================================================
# =================================================================================================



# ------------------------------------
#           RawFileContent Class
# ------------------------------------


class RawFileContent:
    def __init__(self, 
                 path: str, 
                 platform_name: str,
                 content: Union[list,dict], 
                 header: str=None):
        
        self.path = path
        self.platform_name = platform_name
        self.header = header
        self.content = content
    def __str__(self):
        headerstr = f"\n\theader={self.header}," if self.header is not None else ""
        return f"RawFileContent(\n\tpath={self.path},{headerstr}\n\tplatform_name={self.platform_name}\n\tcontent={json.dumps(self.content, indent=4)}\n)"
    def __repr__(self):
        return self.__str__()


class FileTypeError(Exception):
    pass

# ------------------------------------
#           RawFileReader Class
# ------------------------------------

class RawFileReader():

    def __init__(self, log_level=logging.DEBUG):
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(log_level)
        self.logger.debug("FileReader initialized")

        self.failed_files = []
        

    def dir_to_rfc(self,
                   root_path: str,
                   platform_name: str=None,
                   supported_file_types: list=["json", "csv", "html"],
                   ignore_unsupported_files: bool=True
                   ) -> list[RawFileContent]:
        """
        Reads all files in a directory related to a single platform (aka platform).

        Parameters:
            path: str - path to the directory containing files related to a certain platform/platform (i.e. snapchat or apple)
            platform_name: str - name of the platform/platform, user-defined
            supported_file_types: list[str] - list of file types to read from the directory
            ignore_unsupported_files: bool - if True, silently ignores files with unsupported file types; else raises error

        Returns:
            list[RawFileContent] - list of RawFileContent objects, each representing a file in the directory
        """
        if not os.path.exists(root_path) or not os.path.isdir(root_path):
            raise FileNotFoundError(f"Directory not found: {root_path}")
        fcs = []
        for root, _, files in os.walk(root_path):
            for f in files:
                file_path = os.path.join(root, f)
                if ignore_unsupported_files and not any([file_path.lower().endswith(ft) for ft in supported_file_types]):
                    continue
                fcs.extend(self.file_to_rfc(file_path, root_path, platform_name, supported_file_types))
        return fcs
    

    def file_to_rfc(self, 
                    file_path: str, 
                    root_path: str=None,
                    platform_name: str=None,
                    supported_file_types:  list=[".json", ".csv"]) -> list[RawFileContent]:
        
        """
        file to RawFileContent
            # TODO
        """
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")
        if os.path.isdir(file_path):
            raise ValueError("read_file() expects a file path, not a directory path")
        if file_path.endswith(".zip"):
            self.logger.warning(f"Nested zipfile found: {file_path}. Please manually extract the zipfile and try again.")
        if not any([file_path.lower().endswith(ft) for ft in supported_file_types]):
            raise FileTypeError(f"Unsupported file type: {file_path}")
            
        
        try:
            if file_path.lower().endswith(".csv"):
                fcs =  self._read_csv(file_path, platform_name)
            elif file_path.lower().endswith(".json"):
                fcs = self._read_json(file_path, platform_name)
            elif file_path.lower().endswith(".html"):
                fcs = self._read_html(file_path, platform_name)
            else:
                raise FileTypeError(f"Unsupported file type: {file_path}")
            # remove absolute root path from final data structure
            for fc in fcs:
                fc.path = file_path.split(root_path)[-1]
                if fc.path.startswith("/") or fc.path.startswith("\\"):
                    fc.path = fc.path[1:]
            return fcs
        
        except Exception as e:
            #self.logger.error(f"Error reading file: {path} --> {e}")
            self.logger.error(f"Error reading file: {file_path} --> {e}")
            self.failed_files.append(file_path)
            return []
        


    
    #  -+-+-+-+-+- CSV METHODS -+-+-+-+-+-

    def _read_csv(self, 
                  path: str,
                  platform_name: str) -> list[RawFileContent]:
        if self._is_concatenated_csv(path):
            self.logger.debug(f"Concatenated CSV: {path}")
            return self._read_concatenated_csv(path, platform_name)
        else:
            df = pl.read_csv(path, 
                    ignore_errors=True,  # Ignore parsing errors
                    infer_schema_length=10000,  
                    try_parse_dates=False,
                    truncate_ragged_lines=True)
            
            # Drop rows that are completely null
            #df = df.filter(~df.select(pl.all()).is_null().all(axis=1))
            content = df.fill_null('').to_dicts()
            return [RawFileContent(path=path, content=content, platform_name=platform_name)]

    def _is_concatenated_csv(self, path: str) -> bool:
        """
        A "concatenated csv" is a file that contains multiple CSV sections separated by titles and newlines. This is common in Apple's datasets
        Determines if a file is a concatenated CSV file by checking if it contains multiple sections separated by titles and newlines.
        """
        
        with open(path, 'r') as f:
            file_content = f.read()
        
        # Updated regex pattern
        pattern = re.compile(r'^[^\n",]*(\n\s*){2,}[^\n",]*', re.MULTILINE)
        # Search for the pattern in the file content
        match = pattern.search(file_content)
        # return bool(re.search(r'[^\n",](\n\s*){2,}[^\n",]', file_content))
       
        if match:
            return True
        else:
            if path.endswith("iCloudUsageData Set1.csv"):
                self.logger.warning(f"For {path}:  match did not pick up on file, but likely has concatenated contents")
                return True
            return False


    def _read_concatenated_csv(self, 
                               path: str,
                               platform_name: str) -> list[RawFileContent]:
        """
        A "concatenated csv" is a file that contains multiple CSV sections separated by titles and newlines. This is common in Apple's datasets
        Parses a file containing multiple CSV sections separated by titles and newlines into a dictionary of DataFrames.
        """
        
        with open(path, 'r') as f:
            file_content = f.read()
        #segments = re.split(r'[^\n",](\n\s*){2,}[^\n",]', file_content.strip())
        segments = re.split("\n\n\n", file_content)
        fcs = []  # list of RawFileContent objects
        for segment in segments:
            lines = [line.strip() for line in segment.split("\n") if len(line.strip()) > 0]
            if len(lines) >= 2:
                header = lines[0]
                csvstring = "\n".join(lines[1:])
                # # print(f"header: {header}")
                # # print(csvstring, "\n")
                df = pl.read_csv(StringIO(csvstring), ignore_errors=True, infer_schema_length=10000, try_parse_dates=False)
                # # print(df, "\n\n", "=======================\n\n")
                content = df.fill_null('').to_dicts()
                fcs.append(RawFileContent(path=path, content=content, header=header, platform_name=platform_name))
        return fcs
    


    #  -+-+-+-+-+- JSON METHODS -+-+-+-+-+-
    def _read_json(self, 
                   path: str,
                   platform_name: str) -> list[RawFileContent]:
        
        # Try multiple parsing methods iteratively until one works
        robust_parsing_methods = [
            lambda s: json.loads(s),  # Standard JSON
            lambda s: json.loads(s.replace("'", '"')),  # Convert single quotes
            lambda s: demjson3.decode(s, strict=False, allow_trailing_comma=True),  # Lenient parsing
            lambda s: json5.loads(s),  # ES5-style parsing
            lambda s: hjson.loads(s, use_decimal=True, object_pairs_hook=dict),
            lambda s: self._process_json_log_fmt(s)
        ]

        content = None
        with open(path, 'r') as f:
            json_str = f.read()
        for i, method in enumerate(robust_parsing_methods):
            try:
                jsonobj = method(json_str)
                # if "events-2024-00000-of-00001" in path:
                #     logging.debug(f"{path}:  {json.dumps(jsonobj[0:5], indent=4)}\n")
                #content = utils.flatten_dict_list(jsonobj)
                content = jsonobj
                break
            except Exception as e:
                continue  
        if content is None:       
            raise RuntimeError("Unable to parse JSON")
        return [RawFileContent(path=path, content=content, platform_name=platform_name)]



    def _process_json_log_fmt(self, json_string: str) -> list[dict]:
        dicts = []
        for line in json_string.split("\n"):
            if len(line.strip()) == 0:
                continue
            try:
                dicts.append(json.loads(line.strip()))
            except Exception as e:
                logging.debug(f"Failed to parse json line: '{line}'")
                continue
        return dicts



    #  -+-+-+-+-+- HTML METHODS -+-+-+-+-+-
    def _read_html(self, 
                   path: str,
                   platform_name: str) -> list[RawFileContent]:
        """
        Right now this method can only handle classic HTML tables, not complex web pages. #TODO    
        """
        
        with open(path, 'r') as f:
            soup = BeautifulSoup(f, 'html.parser')
        
        if platform_name == 'google' and path.endswith("MyActivity.html"):
            records = self._parse_google_myactivity(soup)
            return [RawFileContent(path=path, content=records, platform_name=platform_name)]

        dfs  = pd.read_html(StringIO(str(soup)))
        fcs = []
        for i, df in enumerate(dfs):
            content = df.fillna('').to_dict(orient='records')
            fcs.append(RawFileContent(path=path, content=content, platform_name=platform_name))
        return fcs
    


    # +++++++++++++++++++  GOOGLE-SPECIFIC PARSING FUNCTIONS +++++++++++++++++++


    # def _parse_google_myactivity(self, soup: BeautifulSoup) -> list[dict]:
    #     #soup = BeautifulSoup(html_content, 'html.parser')
    #     outer_cells = soup.find_all('div', class_='outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp')
    #     data_list = []

    #     for cell in outer_cells:
    #         data_dict = {}
            
    #         # Extract header
    #         header = cell.find('div', class_='header-cell mdl-cell mdl-cell--12-col').get_text(strip=True)
    #         data_dict['Platform'] = header
            
    #         # Extract content cells
    #         content_cells = cell.find_all('div', class_='content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1')
            
    #         # Process activity cell
    #         activity_cell = content_cells[0]
    #         #activity_text = activity_cell.get_text(separator='\n', strip=True).split('\n')
    #         activity_text = activity_cell.get_text(separator='<br>', strip=True).split('<br>')
    #         activity_line = activity_text[0]
    #         data_dict['Activity'] = re.sub(r'\s+', ' ', activity_line)
            
    #         # Check for link in activity
    #         link = activity_cell.find('a')
    #         if link:
    #             data_dict['Activity'] = link.get_text(strip=True)
    #             data_dict['URL'] = link['href']
            
    #         # Process address and timestamp
    #         for line in activity_text[1:]:
    #             if re.search(r'\d{4}', line):
    #                 data_dict['Timestamp'] = line
    #             elif data_dict['Platform'] == 'Maps':
    #                 data_dict['Address'] = line
            
    #         # Process context cell
    #         context_cell = cell.find('div', class_='content-cell mdl-cell mdl-cell--12-col mdl-typography--caption')
    #         if context_cell:
    #             #context_lines = context_cell.get_text(separator='\n', strip=True).split('\n')
    #             context_lines = context_cell.get_text(separator='<br>', strip=True).split('<br>')
    #             for i in range(0, len(context_lines), 2):
    #                 attribute = context_lines[i].replace(':', '').strip()
    #                 value = context_lines[i + 1].strip()
    #                 if attribute == 'Locations':
    #                     location_link = context_cell.find('a')
    #                     if location_link:
    #                         data_dict['Location.URL'] = location_link['href']
    #                 if attribute == 'here':
    #                     continue
    #                 data_dict[attribute] = value
            
    #         data_list.append(data_dict)
        
    #     return data_list

    def _parse_google_myactivity(self, soup: BeautifulSoup) -> list[dict]:
        outer_cells = soup.find_all('div', class_='outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp')
        data_list = []

        for cell in outer_cells:
            data_dict = {}
            
            # Extract header
            header = cell.find('div', class_='header-cell mdl-cell mdl-cell--12-col').get_text(strip=True)
            data_dict['Platform'] = header
            
            # Extract content cells
            content_cells = cell.find_all('div', class_='content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1')
            
            # Process activity cell
            activity_cell = content_cells[0]
            activity_text = activity_cell.get_text(separator='<br>', strip=True).split('<br>')
            activity_line = activity_text[0]
            data_dict['Activity'] = re.sub(r'\s+', ' ', activity_line)
            
            # Check for link in activity
            link = activity_cell.find('a')
            if link:
                data_dict['Activity'] = link.get_text(strip=True)
                data_dict['URL'] = link['href']
            
            # Process address and timestamp
            for line in activity_text[1:]:
                if re.search(r'\d{4}', line):
                    data_dict['Timestamp'] = line
                elif data_dict['Platform'] == 'Maps':
                    data_dict['Address'] = line
            
            # Process context cell
            context_cell = cell.find('div', class_='content-cell mdl-cell mdl-cell--12-col mdl-typography--caption')
            if context_cell:
                #context_lines = context_cell.get_text(separator='<br>', strip=True).split('<br>')
                # Replace <br> with a unique placeholder
                context_lines = context_cell.get_text(separator='[BR]', strip=True).split('[BR]')
                newcontextlines = []
                for i, elem in enumerate(context_lines):
                    if elem == "Locations:" and context_lines[i+1] == "At":
                        context_lines.extend(["Locations:", "At this general area - Based on your past activity"])
                    elif elem in ("At", "this general area", "- Based on your past activity"):
                        continue
                    elif elem == "here":
                        newcontextlines[-1] = newcontextlines[-1] + " " + elem
                    elif elem == ".":
                        newcontextlines[-1] = newcontextlines[-1] + elem
                    else:
                        newcontextlines.append(elem)
                context_lines = newcontextlines

                for i in range(0, len(context_lines), 2):
                    attribute = context_lines[i].replace(':', '').strip()
                    value = context_lines[i + 1].strip()
                    if attribute == 'Locations':
                        location_link = context_cell.find('a')
                        if location_link:
                            data_dict['Location.URL'] = location_link['href']
                            #value = location_link.get_text(strip=True)
                    if attribute == 'here':
                        continue
                    data_dict[attribute] = value
            
            data_list.append(data_dict)
        
        return data_list
        












# =================================================================================================
# =================================================================================================
# =================================================================================================
# ===================                                                           ===================
# ===================        TRANFORM RAW FILE CONTENT TO DATAFRAME             ===================
# ===================                                                           ===================
# =================================================================================================
# =================================================================================================
# =================================================================================================




class DataTransformer():
    def __init__(self, log_level=logging.DEBUG, sep = ".", flatten_1d_lists=True, max_1d_list_size=15):
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(log_level)
        self.logger.debug("DataTransformer initialized")
        self.sep = sep
        self.flatten_1d_lists = flatten_1d_lists
        self.max_1d_list_size = max_1d_list_size 



    # +++++++++++++++++++ TOP LEVEL PARSING FUNCTIONS +++++++++++++++++++
   
    def rfc_to_df(self, fc: Union[list[RawFileContent], RawFileContent]) -> pd.DataFrame:
        """ RawFileContent to DataFrame. Input can be a single RawFileContent object or contain multiple"""
        if isinstance(fc, list) and all(isinstance(f, RawFileContent) for f in fc):
            dfs =  [self.single_rfc_to_df(f) for f in fc]
            return self.concatenate_dfs([df for df in dfs if df is not None]) 
        elif isinstance(fc, RawFileContent):
            return self.single_rfc_to_df(fc)
        else:
            raise TypeError("Invalid input of type: ", type(fc))


    def single_rfc_to_df(self, fc: RawFileContent) -> list[dict]:

        """
        # TODO
        Returns:
            list[dict]: A list of dictionaries, "records" orientation, although
            not all attributes in various dictionaries may be the same
        """
        if not isinstance(fc, RawFileContent):
            raise TypeError("Invalid type for file_content")
        
        try:
            # facebook
            if fc.platform_name.lower() in ('facebook', 'fb'):
                records = self._meta_rfc_to_records(fc)
            # instagram -- same as facebook
            elif fc.platform_name.lower() in ('instagram', 'insta', 'ig'):
                records = self._meta_rfc_to_records(fc)
            # discord
            elif fc.platform_name.lower() == 'discord':
                records = self._generic_rfc_to_records(fc)
            # snapchat 
            elif fc.platform_name.lower() in ('snap', 'snapchat', 'sc'):
                if fc.path.endswith('chat_history.json'):
                    contents = []
                    for sender, msgs in fc.content.items():
                        for msg in msgs:
                            msg['Sender'] = sender
                            contents.append(msg)
                    fc.content = contents
                records = self._generic_rfc_to_records(fc)
            # apple/icloud
            elif 'apple' in fc.platform_name.lower() or 'icloud' in fc.platform_name.lower():
                records = self._generic_rfc_to_records(fc)
            # google
            elif fc.platform_name.lower() == 'google':
                records = self._generic_rfc_to_records(fc)
            else:
                raise ValueError(f"Unknown platform: {fc.platform_name}")
            
            if self.is_empty(records):
                self.logger.warning(f"empty records in {fc.path} {fc.header if fc.header is not None else ''}:  {records}")
                return None
        except Exception as e:
            self.logger.error(f"Error in {fc.platform_name} file {fc.path} {fc.header if fc.header is not None else ''}")
            raise e
        try:
            return self._records_to_df(records, fc.path)
        except Exception as e:
            self.logger.error(f"Error while transforming to df: {e}")
            return None
    
    def _generic_rfc_to_records(self, fc: RawFileContent) -> list[dict]:
        if fc.header is None:
            dct = fc.content
        else:
            dct = {fc.header: fc.content}

        records = self.flatten_json_to_list(dct)
        records = self.no_more_nested_lists(records)
        return records


    def _meta_rfc_to_records(self, fc: RawFileContent) -> list[dict]:
        records = None
        format_type = self.meta_infer_format(fc)
        if format_type == "ent" or format_type == "lv":
            records = self.flatten_json_to_list(self.meta_parse_ent(fc.content))
        elif format_type == "name-desc-entries":
            records = self.flatten_json_to_list(self.meta_parse_name_desc_ent(fc.content))
        elif format_type == "ent-list" or format_type == "lv-list":
            lst = []
            for item in fc.content:
                lst.extend(self.flatten_json_to_list(self.meta_parse_ent(item)))
            records = lst
        else:
            records = self.flatten_json_to_list(fc.content)

        # print("\nrecords: ")
        # print(records)
        records = self.no_more_nested_lists(records)
        # print("\nrecords2: ")
        # print(records)
        return records
    


    # +++++++++++++++++++ IO FUNCTIONS +++++++++++++++++++


    def _records_to_df(self, records: list[dict], path:str ) -> pd.DataFrame:
        if not isinstance(records, list) or not all(isinstance(record, dict) for record in records):
            raise TypeError("Invalid type for records:  ", records)
        newrows = []
        for i, d in enumerate(records):
            for k, v in d.items():
                if self.is_empty(v):
                    v = ""
                newrows.append({'path': path, 'entity_id': i, 'attribute': k, 'value': v})

        return pd.DataFrame(newrows)


    def concatenate_dfs(self, dfs: list[pd.DataFrame]) -> pd.DataFrame:
        if not isinstance(dfs, list):
            raise TypeError("Invalid type for dfs -- must be list")
        
        if not all(isinstance(df, pd.DataFrame) for df in dfs):
            raise TypeError("Invalid type for dfs -- all elems must be pd.DataFrame: ", [{i, type(df)} for i, df in enumerate(dfs) if not isinstance(df, pd.DataFrame)])
        start_idx = 0
        for i, df in enumerate(dfs):
            #df['original_id'] = df['entity_id']
            df['entity_id'] = df['entity_id'] + start_idx
            start_idx = df['entity_id'].max() + 1
        return pd.concat(dfs, ignore_index=True)




    # +++++++++++++++++++ JSON FLATTENING FUNCTIONS +++++++++++++++++++

    def no_more_nested_lists(self, records: list):
        if records is not None:
            if isinstance(records, list) \
            and len(records) > 0 \
            and all(isinstance(sublist, list) for sublist in records) \
            and len(records[0]) > 0 :
                records = [d for sublist in records for d in sublist]
        
        return records


    def is_empty(self, data):
        if data == [] \
        or data == [{}] \
        or data == {} \
        or data == "" \
        or data == None:
            return True
        return False
    


    def flatten_json_to_list(self, data: Union[dict, list]) -> list[dict]:
        """
        Parameters:
            data (list | dict): The data to flatten
            parent_attribute (str, optional): When flattening nested data, this is the attribute of the parent element.
        """
        
        flattened_list = []
        if isinstance(data, list):
            for item in data:
                flattened_list.append(self._flatten(item))
        elif isinstance(data, dict):
            # if is one dimensional dictionary (no nested lists or dictionaries inside), then add as-is
            if all(isinstance(v, (str, int, float)) for v in data.values()):
                flattened_list.append(data)
            else:
                flattened_list.append(self.group_enumerated_jsons(self._flatten(data)))
        return flattened_list



    def _flatten(self, data: Union[list, dict], parent_attribute="") -> dict:
        """
        Parameters:
            data (list | dict): The data to flatten
            parent_attribute (str, optional): When flattening nested data, this is the attribute of the parent element.
        
        Returns:
            dict: A flattened dictionary
        """
        
        if data is None:
            self.logger.warning("_flatten(): data is None")
            return {}

        elems = []
        if isinstance(data, dict):
            for k, v in data.items():
                new_attribute = f"{parent_attribute}{self.sep}{k}" if parent_attribute else k
                # Case 1A: If any of the values in the dictionary are lists or dictionaries, then flatten this structure
                if isinstance(v, (dict, list)):
                    elems.extend(self._flatten(v, new_attribute).items())
                # Case 1B: If the value is a singleton (i.e. string, int, float, etc), then add to the flattened list 
                else:
                    elems.append((new_attribute, v)) # Case 1: If a dictionary, then flatten the dictionary
        elif isinstance(data, list):
            # Case 2A: If a list is empty, then return empty string where data should be to prevent further recursion
            if len(data) == 0:
                elems.append((parent_attribute, ""))
            # Case 2B: If a list contains only one element, then flatten the element into the parent attribute
            elif len(data) == 1:
                elems.extend(self._flatten(data[0], parent_attribute).items())
            
            #  Case 2C: If a list contains only 'singleton' elements (i.e. strings, ints, floats) and no dictionaries
            #  or lists, then flatten the list into a single string. List of 'singletone' must be less than
            #  max_1d_list_size for this to apply.
            elif self.flatten_1d_lists \
            and all(isinstance(e, (str, int, float)) for e in data) \
            and len(data) <= self.max_1d_list_size:
                elems.append((parent_attribute, ", ".join(str(e) for e in data)))
            
            # Case 2D: If a list contains dictionaries or lists, then flatten each element in the list
            else:
                for i, v in enumerate(data):
                    new_attribute = f"{parent_attribute}{self.sep}{i}" if parent_attribute else str(i)
                    if isinstance(v, (dict, list)):
                        elems.extend(self._flatten(v, new_attribute).items())
                    else:
                        elems.append((new_attribute, v))
        else:
            elems.append((parent_attribute, data))
        return dict(elems)
    


    def group_enumerated_jsons(self, data):

        # only run this sequence if all attributes have a common enumerated part
        # e.g. "0.foo", "0.bar", "1.foo", "1.bar" 
        """
        TODO
        """
        
        has_digits = [any(part.isdigit() for part in attribute.split(self.sep)) for attribute in data.keys()]
        if not any(has_digits):
            return data
        
        grouped_data = defaultdict(dict)
        reg_data = {}
        for k, v in data.items():
            parts = k.split(self.sep)
            top_attribute = parts[0]
            has_digits = any(part.isdigit() for part in parts)
            
            if not has_digits:
                reg_data[k] = v
                continue
            
            for i, part in enumerate(parts):
                if part.isdigit():
                    group_attribute = self.sep.join(parts[:i])
                    grouped_data[f"{top_attribute}{self.sep}{part}"][f"{group_attribute}{self.sep}{self.sep.join(parts[i+1:])}"] = v
                    break

        result = [group for group in grouped_data.values()]
        if reg_data:
            result.append(reg_data)
        return result
    


    # +++++++++++++++++++  META-SPECIFIC PARSING FUNCTIONS +++++++++++++++++++



    """
Meta  (Facebook and Instagram) has a number of weirdly formatted JSON files where the 
attribute doesn't have semantic relevance or meaning to the data content. In some of these files,
the attribute instead refers to the structure of the data, for instance "vec" or "dict". This is
unhelpful for our use-case, since our goal is to make SARPs more readable and understandable,
and our event classification procedure requires dictionary attributes have semantic relevance to 
the contents of the dictionary value. 

Below we will provide examples of 3 different data formats we observed with hierarchical
structural attributes:

-+-+-+-+-+--+-+-+-+-+-         (1) ENT_NAME FORMAT         -+-+-+-+-+--+-+-+-+-+-

[EXAMPLE ORIGINAL FILE FORMAT] 

[EXAMPLE GOAL/RESULT FORMAT]


-+-+-+-+-+--+-+-+-+-+- (2) NAME-DESCRIPTION-ENTRIES FORMAT -+-+-+-+-+--+-+-+-+-+-

[EXAMPLE ORIGINAL FILE FORMAT] 
    {
    "language_and_locale_v2": [
        {
        "name": "Language Settings",
        "description": "Your preferred language settings",
        "children": [
            {
            "name": "Selected Language",
            "description": "The language you've chosen for your Facebook experience",
            "entries": [
                {
                "data": {
                    "value": "en_US"
                }
                }
            ]
            }, ...

[NOTE]: The first level might also just be "entries" rather than children

[EXAMPLE GOAL/RESULT FORMAT]
    [
        {
            "language_and_locale_v2.name": "Language Settings -- Selected Language",
            "language_and_locale_v2.description": "Your preferred language settings -- The language you've chosen for your Facebook experience",
            "language_and_locale_v2.data.value": "en_US"
        }, ...
    ]

-+-+-+-+-+--+-+-+-+-+-      (3) STRING MAP FORMAT       -+-+-+-+-+--+-+-+-+-+-

[EXAMPLE ORIGINAL FILE FORMAT] 

    {
    "profile_profile_change": [
        {
        "title": "Profile Change",
        "media_map_data": {
            
        },
        "string_map_data": {
            "Changed": {
                "href": "",
                "value": "Email",
                "timestamp": 0
            },
            "Previous Value": {
                "href": "",
                "value": "",
                "timestamp": 0
            },
            "New Value": {
                "href": "",
                "value": "bob.researcher24@gmail.com",
                "timestamp": 0
            },
            "Change Date": {
                "href": "",
                "value": "",
                "timestamp": 1731089573
            }
        }
        },
        ...

[EXAMPLE GOAL/RESULT FORMAT]
    [
        { 
            "profile_profile_change.title": "Profile Change",
            "profile_profile_change.Changed.value": "Email",
            "profile_profile_change.Previous Value.value": "",
            "profile_profile_change.New Value.value": "bob.researcher24@gmail.com",
            "profile_profile_change.Change Date.timestamp": 1731089573
        }, ...
    ]

    """

    def meta_infer_format(self, fc: RawFileContent) -> str:
        """
        # TODO documentation
        """
        
        if not isinstance(fc, RawFileContent):
            raise TypeError("Invalid type for file_content")
        dct = fc.content
        
        # (1)  check if it's the 'entries' format...
        if isinstance(dct, dict) \
            and "label_values" in dct:
            if "ent_name" in dct:
                return "ent"
            else: 
                return "lv"
        
        # ... or a list of objects with 'entries' format (see above)
        if isinstance(dct, list) \
            and len(dct) > 0 \
            and isinstance(dct[0], dict) \
            and "label_values" in dct[0]:
            if "ent_name" in dct[0]:
                return "ent-list"
            else:
                return "lv-list"
        
        # (2)  check if it's the 'name-description-entries' format
        if isinstance(dct, dict):
            try:
                lst = dct.get(list(dct.keys())[0])
                if isinstance(lst, list) \
                and len(lst) > 0:
                    if isinstance(lst[0], dict) \
                    and "name" in lst[0] \
                    and "description" in lst[0] \
                    and ("children" in lst[0]) or ("entries" in lst[0]):
                        return "name-desc-entries"
            except:
                self.logger.error(f"Error in meta_infer_format: {fc.path}")
        
        # (3) check if it's the 'string_map_data' format
        if isinstance(dct, dict):
            try:
                lst = dct.get(list(dct.keys())[0])
                if isinstance(lst, list) \
                and len(lst) > 0:
                    if isinstance(lst[0], dict) \
                    and "title" in lst[0] \
                    and "string_map_data" in lst[0]:
                        return "string_map_data"
            except:
                self.logger.error(f"Error in meta_infer_format: {fc.path}")
        
        return "unknown"
    


    # ------------------- (1) ENT_NAME FORMAT ---------------------

    def meta_parse_ent(self, dct: dict):
        root_attribute = dct.get('ent_name') + self.sep if dct.get('ent_name') is not None else ""
        label_values = {}
        lvlist = self._ent_iterable_helper(dct["label_values"])
        # print("lvlist", lvlist)
        for item in lvlist:
            for k, v in item.items():
                if k not in label_values:
                    label_values[f"{root_attribute}{k}"] = v
        return label_values



    def _ent_iterable_helper(self, data: Union[dict, list], recursion=0):
        sp = "".join( ["  "] * (recursion*4))  # Indentation for debugging
        try:
            if isinstance(data, list):
                return [self._ent_iterable_helper(item) for item in data]
            
            elif isinstance(data, dict):


                # print(f"{sp}DATA", data)  # Debugging line to see the structure of the data being processed
                nested = ""
                has_nested_structure = 'dict' in data or 'vec' in data


                if 'dict' in data and data['dict'] != []:

                    # added 4.3
                    # if all((isinstance(d, dict) and len(d) == 1 and 'timestamp_value' in d) for d in data['dict']):
                    #     nested = {'timestamp_values':  [d.get('timestamp_value') for d in data['dict']]}#data['dict']
                    # end add
                    # else:
                    nested = {}
                    for item in data['dict']:
                        # print(f"{sp}ITEM: ", item)
                        minidct = self._ent_iterable_helper(item, recursion=recursion + 1)
                        # print(f"{sp}MINIDICT: ", minidct)
                        nested.update(minidct)
                elif 'vec' in data and data['vec'] != []:
                    nested = [self._ent_iterable_helper(item, recursion=recursion+1) for item in data['vec']]
                
                # print(f"{sp}nested", nested)  # Debugging line to see the nested structure being processed
                # if the only attribute is 'vec' or 'dict', return 'nested' otherwise continue on
                if len(data.keys()) == 1 and has_nested_structure:
                    # print(f"{sp}nested1: ", nested)
                    return nested
                num_value_fields = sum(1 for k in data if k in ['value', 'timestamp_value', 'vec', 'dict'])
                num_attribute_fields = sum(1 for k in data if k in ['ent_field_name', 'label', 'title'])
                
                if num_value_fields > 1:
                    raise ValueError(f"Invalid leaf node (multiple value fields) {data}")
                
                if num_attribute_fields == 0:
                    # value singleton
                    if num_value_fields == 1:
                        if has_nested_structure:
                            return nested
                        if 'timestamp_value' in data and len(data) == 1: # changed 4.3
                            return data
                        return data.get('value') if 'value' in data else data.get('timestamp_value') # changed 4.3
                    
                    # totally empty element --> num_val_fields == 0:
                    return None
                
                root_attribute = self._ent_get_rootattribute(data)
                if has_nested_structure:
                    return {root_attribute: nested} if (root_attribute is not None and root_attribute != '') else nested
                else:
                    val = data.get('value') if 'value' in data else data.get('timestamp_value')
                    return {root_attribute: val} if (root_attribute is not None and root_attribute != '') else val
                    #return {root_attribute: data.get('value') if 'value' in data else data.get('timestamp_value')}

            else:
                # print(f"Invalid data type: {type(data)}:   {data}")
                return data

        except Exception as e:
            self.logger.error(f"Error in _ent_iterable_helper \n{data} ")
            raise e
    



    def _ent_get_rootattribute(self, dct: dict) -> str:
        validattributes = [dct.get(k, None) for k in ['ent_field_name', 'title', 'label']]
        validattributes = [k for k in validattributes if k is not None]
        if len(validattributes) == 0:
            return None
        root_attribute = validattributes[0]
        if len(validattributes) == 2:
            root_attribute = f"{validattributes[0]} ({validattributes[1]})"
        elif len(validattributes) == 3:
            root_attribute = f"{validattributes[0]} ({validattributes[1]}) - {validattributes[2]}"
        return root_attribute



    # ------------ (2) NAME-DESCRIPTION-ENTRIES FORMAT ------------

    def meta_parse_name_desc_ent(self, dct: dict):
        records = []
        for top_attribute, lst in dct.items():    # top attribute is "language_and_locale_v2"
            for name_desc_dict in lst:
                nameattribute = f"{top_attribute}{self.sep}name"
                descattribute = f"{top_attribute}{self.sep}description"
                record_template = {
                    nameattribute: name_desc_dict.get("name"),
                    descattribute: name_desc_dict.get("description")
                }
                
                if not self.is_empty(name_desc_dict.get("children")):
                    for child_dict in name_desc_dict.get("children"):
                        record_template2 = {
                            nameattribute: f"{record_template[nameattribute]} -- {child_dict.get('name')}",
                            descattribute: f"{record_template[descattribute]} -- {child_dict.get('description')}"
                        }
                        records.extend(self._name_desc_ent_helper(child_dict.get("entries", []), record_template2))
                
                if not self.is_empty(name_desc_dict.get("entries")):
                    records.extend(self._name_desc_ent_helper(name_desc_dict.get("entries", []), record_template))

        return records
                        
                       
    def _name_desc_ent_helper(self, entries: list, record_dict_template: dict) -> list:
        records = []
        for entry in entries:
            if not isinstance(entry, dict) or self.is_empty(entry):
                continue
            record = record_dict_template.copy()
            record.update(self._flatten(entry))   # this might get messed up?
            records.append(record)
        return records if records != [] else ""   




    # ---------------- (3) STRING_MAP_DATA FORMAT -----------------

    def meta_parse_string_map(self, dct1: dict):
        records = []
        for top_attribute, lst in dct1.items():  # i.e. top_attribute = "profile_profile_change"
            for dct2 in lst:  # dict
                record = {}
                if dct2.get('title', "") != "":
                    record[f"{top_attribute}{self.sep}title"] = dct2.get('title')

                if not self.is_empty(dct2.get('media_map_data')):
                    self.logger.warning(f"media_map_data not empty: {dct2.get('media_map_data')}. not handling this case")
                
                string_map_data = dct2.get('string_map_data')
                if not self.is_empty(string_map_data) and isinstance(string_map_data, dict):
                    for mid_attribute, dct3 in string_map_data.items():  # i.e. mid_attribute = "Changed", "Previous Value", etc.
                        append = {k:v for k, v in dct3.items() if v != ""}
                        if 'timestamp' in append and append['timestamp'] == 0:
                            del append['timestamp']
                        if self.is_empty(append):
                            record[f"{top_attribute}{self.sep}{mid_attribute}"] = ""
                        else:
                            for k, v in append.items():
                                record[f"{top_attribute}{self.sep}{mid_attribute}{self.sep}{k}"] = v

                # flag if dictionary has weird attributes I haven't handled
                if len(set(list(dct2.keys())).union(set(['title', 'media_map_data', 'string_map_data']))) > 3:
                    raise ValueError(f"Invalid format for string_map_data: {dct2}")
                
                records.append(record)
        return records
    
