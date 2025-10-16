import pandas as pd
import re
import hashlib


DEFAULT_SEED_LIST = [
    'event(?!s)',  # match 'event' but not 'events'
    'context',
    'title',
    '(?<!trans)action',
    'type',
    'reason'
    'source',
    'product',
    'state',
    'topic',
    'activity'
]



def identify_target_attribute_candidates(df_map: dict[str, pd.DataFrame],
                                       seed_list: list = DEFAULT_SEED_LIST,
                                       print_num_result=False) -> dict[str, set[str]]:
    """
        Takes in a list of "seed" terms and a dictionary of dataframes, and returns a dictionary
        of platform names and the set of attributes that contain any of the seed terms.

        This is not the final list of 'contextual' attributes, as this is identified manually.
    """
    
    attributes_containing_seed_terms = {}
    for platform, df in df_map.items():
        is_candidate = lambda attribute: any(re.search(term, attribute.lower()) for term in seed_list)
        attributes_containing_seed_terms[platform] = set([attribute for attribute in df['attribute'].unique() if is_candidate(attribute)])

    if print_num_result:
        print("Platform:  \t Num 'important' attributes")
        for platform, attributes in attributes_containing_seed_terms.items():
            print(f"{platform}:  \t {len(attributes)}")
    
    return attributes_containing_seed_terms



def reduce_candidate_attributes(platform: str, candidate_attributes:list = None) -> list:

    # APPLE - i could ahve definitely written a more efficient way of doing this
    if platform.lower() == 'apple':
        _apple_remove_str_full = [
            'ASN State', 'Account Link Type', 'Account Type', 'Activity Date', 'Asset Type',
            'Backup Item Type', 'Backup Type','Charging Type', 'Click Target Type','Completion State',
            'Content Type', 'Count', 'Days Of Activity', 'Device Type', 'Event Created Date', 'Event Date',
            'Event Date Time', 'Event ID', 'Event Post Date Time', 'Event Receipt Time', 'Event Time',
            'Event Version', 'Family Member Type', 'Hardware Type', 'Item Type', 'Map First Date Activity',
            'Offer Eligibility Type', 'Page Type', 'Payment', 'Phonetic', 'Product Type',
            'Product Type', 'Purchase', 'Size', 'Subscriber Type', 'Subscription State',
            'Timestamp', 'Transfer Type', 'URL', 'User Type',
            'Duration', 'Offer Placement Type', 'Event Status', 'Result', 'User Actions'
            'Event Details', 'Topic'  # doesn't provide info beyond 'event type
        ]
        appleattributes = [
            k for k in candidate_attributes if not (
                (len(k.split('.')) > 1 and ("Event" in k.split('.')[0] or "Activity" in k.split('.')[0]) and not any(term in ".".join(k.split('.')[1:]).lower() for term in DEFAULT_SEED_LIST)) \
                or any(term in k for term in _apple_remove_str_full)
        )]
        return sorted(appleattributes)
    # GOOGLE
    elif platform.lower() == 'google':
        return sorted(['Header', 'Activity Type', 'Change Type', 'Title'])
    # INSTAGRAM
    elif platform.lower() == 'instagram':
        return sorted([
            'account_history_account_active_status_changes.string_map_data.Activation Type.value',
            'account_history_account_privacy_history.title',
            'account_history_password_change_history.title',
            'profile_profile_change.title',
            'settings_notification_preferences.string_map_data.Type.value'
        ])
    # FACEBOOK
    elif platform.lower() == 'facebook':
        return sorted([
            'used_ip_address_v2.action',
            'attachments.data.life_event.title',
            'account_accesses_v2.action',
            'account_activity_v2.action',
            'MAEntOFALaserData.Events (Events).Event',
            'admin_records_v2.event',
            'profile_updates_v2.title'
        ])
    # SNAPCHAT
    elif platform.lower() == 'snapchat':
        return sorted([
            'Engagement.Event',
            'Interactions.App Interactions',
            'Interactions.Web Interactions',
            'My AI Content.Type',
            'Spotlight History.Action Type',
        ])
    elif platform.lower() == 'discord':
        return sorted(['event_type', 'destination_pane', 'profile_action'])
    else:
        raise ValueError(f"Platform {platform} not recognized, must be one of 'apple', 'google', 'instagram', 'facebook', 'snapchat', or 'discord'")




def cluster_groups(df, target_attributes, discord=False):

    # Apply the process_group function to each group
    df = df.groupby('entity_id').apply(
        _get_groupid, 
        target_attributes=target_attributes,
        discord=discord)
    
    df = df.reset_index(drop=True)
    return df

def _get_groupid(group, target_attributes, discord=False):
    # Step 1: Create 'attributestr'
    attributestr = ','.join(sorted(group['attribute'].unique()))

    # Step 2: Create 'avstr'
    # avstr = ','.join(
    #     f"{row['attribute']}:{row['value']}" for _, row in group.iterrows() if row['attribute'] in target_attributes
    # )
    target_avpairs = [(row['attribute'], row['value']) for _, row in group.iterrows() if row['attribute'] in target_attributes and row['value'] is not None]
    target_avstr = ','.join(f"{attribute}:{value}" for attribute, value in sorted(target_avpairs, key=lambda x: x[0]))

    # Step 3: Create 'final_string'
    filename = group['path'].iloc[0]
    
    if discord and 'events' in filename:
        final_string = f"{target_avstr}"
    else: 
        final_string = f"{filename}#{attributestr}#{target_avstr}"

    # Step 4: Assign hash of 'final_string' to 'group_id' for every row in the group
    #group['group_id'] = hashlib.md5(final_string.encode()).hexdigest()  # hopefully not too slow
    group['group_id'] = final_string

    # if filename == 'account/user.json':
    #     print(f"{group['entity_id'].iloc[0]} ---\n\t\t{final_string}\n\t\t{group['group_id'].iloc[0]}")


    return group




# def hash_entry(filename: str, entry: dict, target_attributes: list) -> str:
#     """
#     Hashes an entry dictionary to a unique string.
#     """
#     # Sort the attributes to ensure consistent ordering
#     sorted_attributes = sorted(entry.keys())
    
#     target_av_pair_str = ""
#     for attribute in sorted_attributes:
#         if attribute in target_attributes:
#             target_av_pair_str += f"{attribute}:{entry[attribute]};"

#     final_string = f"{filename}#{sorted_attributes}#{target_av_pair_str}"
#     return hashlib.md5(final_string.encode()).hexdigest()  # hopefully not too fast?
     

# def df_calculate_typeIDs(df: pd.DataFrame, target_attributes: list) -> pd.DataFrame:
    
#     df.groupby('entity_id')


# def hash_entry_df()
    