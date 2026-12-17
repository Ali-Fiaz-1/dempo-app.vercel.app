/// Data models for the API responses used in Phase 1.
library;

class RoleInfo {
  RoleInfo({required this.key, required this.name, required this.scope, required this.permissions});

  factory RoleInfo.fromJson(Map<String, dynamic> json) => RoleInfo(
        key: json['key'] as String,
        name: json['name'] as String,
        scope: json['scope'] as String,
        permissions: (json['permissions'] as List).cast<String>().toSet(),
      );

  final String key;
  final String name;
  final String scope; // all | branch | self
  final Set<String> permissions;
}

class BranchRef {
  BranchRef({required this.id, required this.name, this.city});

  factory BranchRef.fromJson(Map<String, dynamic> json) =>
      BranchRef(id: json['id'] as String, name: json['name'] as String, city: json['city'] as String?);

  final String id;
  final String name;
  final String? city;
}

class Me {
  Me({
    required this.id,
    required this.email,
    required this.fullName,
    required this.role,
    this.avatarUrl,
    this.phone,
    this.nickname,
    this.branch,
    this.employeeId,
    this.employeeCode,
    this.monitoringAcceptedAt,
    this.mfaEnabled = false,
  });

  factory Me.fromJson(Map<String, dynamic> json) => Me(
        id: json['id'] as String,
        email: json['email'] as String,
        fullName: json['full_name'] as String,
        phone: json['phone'] as String?,
        nickname: json['nickname'] as String?,
        avatarUrl: json['avatar_url'] as String?,
        role: RoleInfo.fromJson(json['role'] as Map<String, dynamic>),
        branch: json['branch'] == null ? null : BranchRef.fromJson(json['branch'] as Map<String, dynamic>),
        employeeId: json['employee_id'] as String?,
        employeeCode: json['employee_code'] as String?,
        monitoringAcceptedAt: DateTime.tryParse(json['monitoring_accepted_at'] as String? ?? ''),
        mfaEnabled: json['mfa_enabled'] as bool? ?? false,
      );

  final String id;
  final String email;
  final String fullName;
  final String? phone;
  final String? nickname;
  final String? avatarUrl;
  final RoleInfo role;
  final BranchRef? branch;
  final String? employeeId;
  final String? employeeCode;

  /// AUTH-11: null until the person has accepted the monitoring notice.
  final DateTime? monitoringAcceptedAt;

  /// Two-step sign-in (authenticator app) is on.
  final bool mfaEnabled;

  bool get needsMonitoringNotice => monitoringAcceptedAt == null;

  /// The same person with a new photo address (null removes it).
  Me withAvatar(String? url) => Me(
        id: id,
        email: email,
        fullName: fullName,
        role: role,
        phone: phone,
        nickname: nickname,
        avatarUrl: url,
        branch: branch,
        employeeId: employeeId,
        employeeCode: employeeCode,
        monitoringAcceptedAt: monitoringAcceptedAt,
        mfaEnabled: mfaEnabled,
      );

  Me withMfa(bool on) => Me(
        id: id,
        email: email,
        fullName: fullName,
        role: role,
        phone: phone,
        nickname: nickname,
        avatarUrl: avatarUrl,
        branch: branch,
        employeeId: employeeId,
        employeeCode: employeeCode,
        monitoringAcceptedAt: monitoringAcceptedAt,
        mfaEnabled: on,
      );

  /// The same person after editing name, phone and nickname.
  Me withProfile({required String fullName, String? phone, String? nickname}) => Me(
        id: id,
        email: email,
        fullName: fullName,
        role: role,
        phone: phone,
        nickname: nickname,
        avatarUrl: avatarUrl,
        branch: branch,
        employeeId: employeeId,
        employeeCode: employeeCode,
        monitoringAcceptedAt: monitoringAcceptedAt,
        mfaEnabled: mfaEnabled,
      );

  Me withNoticeAccepted() => Me(
        id: id,
        email: email,
        fullName: fullName,
        role: role,
        phone: phone,
        nickname: nickname,
        avatarUrl: avatarUrl,
        branch: branch,
        employeeId: employeeId,
        employeeCode: employeeCode,
        monitoringAcceptedAt: DateTime.now(),
        mfaEnabled: mfaEnabled,
      );

  String get firstName => fullName.split(' ').first;

  bool can(String permission) => role.permissions.contains(permission);
  bool canAny(Iterable<String> permissions) => permissions.any(can);
}

class Branch {
  Branch({
    required this.id,
    required this.name,
    required this.code,
    required this.city,
    required this.status,
    required this.workStart,
    required this.workEnd,
    required this.workingDays,
    required this.employeeCount,
    required this.departmentCount,
    this.address,
    this.phone,
    this.managerId,
    this.managerName,
    this.managerEmail,
    this.officeNetworks = const [],
    this.faceMode = 'button',
  });

  factory Branch.fromJson(Map<String, dynamic> json) {
    final manager = json['manager'] as Map<String, dynamic>?;
    return Branch(
      id: json['id'] as String,
      name: json['name'] as String,
      code: json['code'] as String,
      city: json['city'] as String,
      address: json['address'] as String?,
      phone: json['phone'] as String?,
      status: json['status'] as String,
      workStart: (json['work_start'] as String).substring(0, 5),
      workEnd: (json['work_end'] as String).substring(0, 5),
      workingDays: (json['working_days'] as List).cast<int>(),
      employeeCount: json['employee_count'] as int? ?? 0,
      departmentCount: json['department_count'] as int? ?? 0,
      managerId: manager?['id'] as String?,
      managerName: manager?['full_name'] as String?,
      managerEmail: manager?['email'] as String?,
      officeNetworks: ((json['office_networks'] as List?) ?? const []).cast<String>(),
      faceMode: json['face_mode'] as String? ?? 'button',
    );
  }

  final String id;
  final String name;
  final String code;
  final String city;
  final String? address;
  final String? phone;
  final String status;
  final List<String> officeNetworks;
  final String faceMode; // button | face_or_button | face
  final String workStart;
  final String workEnd;
  final List<int> workingDays;
  final int employeeCount;
  final int departmentCount;
  final String? managerId;
  final String? managerName;
  final String? managerEmail;

  bool get isActive => status == 'active';

  static const _dayNames = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

  String get offDaysLabel {
    final off = [for (var d = 0; d < 7; d++) if (!workingDays.contains(d)) _dayNames[d]];
    return off.isEmpty ? 'No off days' : '${off.join(', ')} off';
  }
}

class Department {
  Department({required this.id, required this.branchId, required this.name, required this.employeeCount, this.headName});

  factory Department.fromJson(Map<String, dynamic> json) => Department(
        id: json['id'] as String,
        branchId: json['branch_id'] as String,
        name: json['name'] as String,
        headName: json['head_name'] as String?,
        employeeCount: json['employee_count'] as int? ?? 0,
      );

  final String id;
  final String branchId;
  final String name;
  final String? headName;
  final int employeeCount;
}

class NamedRef {
  NamedRef(this.id, this.name);

  static NamedRef? maybe(dynamic json) =>
      json == null ? null : NamedRef((json as Map)['id'] as String, json['name'] as String);

  final String id;
  final String name;
}

class Employee {
  Employee({
    required this.id,
    required this.code,
    required this.fullName,
    required this.email,
    required this.status,
    required this.branch,
    this.phone,
    this.position,
    this.photoUrl,
    this.department,
    this.joiningDate,
    this.gender,
    this.dateOfBirth,
    this.cnic,
    this.address,
    this.shift,
    this.monthlySalary,
  });

  factory Employee.fromJson(Map<String, dynamic> json) => Employee(
        id: json['id'] as String,
        code: json['employee_code'] as String,
        fullName: json['full_name'] as String,
        email: json['email'] as String,
        phone: json['phone'] as String?,
        position: json['position'] as String?,
        status: json['status'] as String,
        photoUrl: json['photo_url'] as String?,
        branch: NamedRef.maybe(json['branch'])!,
        department: NamedRef.maybe(json['department']),
        joiningDate: DateTime.tryParse(json['joining_date'] as String? ?? ''),
        gender: json['gender'] as String?,
        dateOfBirth: DateTime.tryParse(json['date_of_birth'] as String? ?? ''),
        cnic: json['cnic'] as String?,
        address: json['address'] as String?,
        shift: NamedRef.maybe(json['shift']),
        monthlySalary: json['monthly_salary'] == null ? null : num.tryParse('${json['monthly_salary']}'),
      );

  final String id;
  final String code;
  final String fullName;
  final String email;
  final String? phone;
  final String? position;
  final String status;
  final String? photoUrl;
  final NamedRef branch;
  final NamedRef? department;
  final DateTime? joiningDate;
  final String? gender;
  final DateTime? dateOfBirth;
  final String? cnic;
  final String? address;
  final NamedRef? shift;

  /// Only HR and the Super Admin receive it.
  final num? monthlySalary;
}

class PageResult<T> {
  PageResult({required this.items, required this.total, required this.page, required this.pageSize});

  final List<T> items;
  final int total;
  final int page;
  final int pageSize;

  int get firstIndex => total == 0 ? 0 : (page - 1) * pageSize + 1;
  int get lastIndex => (firstIndex + items.length - 1).clamp(0, total);
  bool get hasPrevious => page > 1;
  bool get hasNext => page * pageSize < total;
}

class DashboardSummary {
  DashboardSummary({
    required this.scope,
    required this.branches,
    required this.departments,
    required this.totalEmployees,
    required this.activeEmployees,
    required this.onLeave,
    required this.inactiveEmployees,
  });

  factory DashboardSummary.fromJson(Map<String, dynamic> json) => DashboardSummary(
        scope: json['scope'] as String,
        branches: json['branches'] as int,
        departments: json['departments'] as int,
        totalEmployees: json['total_employees'] as int,
        activeEmployees: json['active_employees'] as int,
        onLeave: json['on_leave'] as int,
        inactiveEmployees: json['inactive_employees'] as int,
      );

  final String scope;
  final int branches;
  final int departments;
  final int totalEmployees;
  final int activeEmployees;
  final int onLeave;
  final int inactiveEmployees;
}
